"""Scrape every bank-auction listing (list pages + detail pages) from foreclosureindia.com.

Usage:  python scrape.py [city-slug] [--delay 0.3] [--workers 4]
Output: auctions.json, auctions.csv, report.html (open in a browser)
"""
import argparse, csv, json, re, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests
from bs4 import BeautifulSoup

BASE = "https://foreclosureindia.com"
HERE = Path(__file__).parent
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"


def get(url, retries=4):
    for i in range(retries):
        try:
            r = S.get(url, timeout=30)
            if r.status_code == 200:
                return r.text
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(1.5 * (i + 1))
    return None


def clean(t):
    return re.sub(r"\s+", " ", t).strip(" -")


def parse_list(html):
    """The site now lists auctions as cards (<li>), not a table."""
    rows = []
    soup = BeautifulSoup(html, "html.parser")
    for li in soup.select("ul.divide-y > li"):
        a = li.select_one("h3 a[href*='/auction/']")
        if not a:
            continue
        sr = a.select_one(".sr-only")
        if sr:
            sr.extract()
        txt = clean(li.get_text(" "))
        m = lambda p: (re.search(p, txt) or [None, ""])[1].strip()
        sub = li.select_one("h3 + p")
        inst = clean(sub.get_text(" ")) if sub else ""
        city, _, bank = inst.partition("\u00b7")
        price = li.select_one("p.text-lg")
        emd = re.search(r"([\u20b9][\s\d,]+)\s*EMD", txt)
        rows.append({
            "Listing ID": m(r"ID\s+(\d+)"),
            "Institution Name": clean(bank),
            "Property Details": clean(a.get_text(" ")),
            "City": clean(city),
            "Application Deadline": m(r"Apply by\s+(\d{1,2} \w{3} \d{4})"),
            "Auction Date": m(r"Auction\s+(\d{1,2} \w{3} \d{4}(?:, \d{1,2}:\d{2} [ap]m)?)"),
            "Reserve Price (list)": clean(price.get_text(" ")) if price else "",
            "EMD": clean(emd.group(1)) if emd else "",
            "URL": a["href"],
        })
    return [r for r in rows if r["Listing ID"]]


def parse_detail(html):
    out = {}
    soup = BeautifulSoup(html, "html.parser")
    for dl in soup.select("dl")[:1]:
        for t, d in zip(dl.find_all("dt"), dl.find_all("dd")):
            k = clean(t.get_text(" ")).rstrip(":")
            v = clean(d.get_text(" ")).replace("Shortlist", "").strip()
            if k and v and k != "Listing ID":
                out[k] = v
    return out


def enrich_vehicle(r):
    """Pull reg/chassis/engine/manufacture date out of free text (the site has no dedicated field)."""
    if not re.search(r"(?i)vehicle|wheeler|tractor|truck|bike", (r.get("Asset Type") or "") + (r.get("Property Details") or "")):
        return
    t = f'{r.get("Asset Details", "")} {r.get("Asset Schedule", "")}'
    pats = {
        "Regd. No.": r"(?i)reg(?:d|istration)?\.?\s*no\.?\s*[:.\-]*\s*([A-Z]{2}[ -]?\d{1,2}[ -]?[A-Z]{0,3}[ -]?\d{3,4})",
        "Chassis No.": r"(?i)chassis\s*no\.?\s*[:.\-&]*\s*([A-Z0-9/\-]{8,})",
        "Engine No.": r"(?i)engine\s*no\.?\s*[:.\-&]*\s*([A-Z0-9/\-]{5,})",
        "Manufacture Date": r"(?i)(?:mfg|manufactur\w*|model|year)\s*(?:date|year|yr)?\s*[:.\-]*\s*((?:[A-Za-z]{3,9}[ ,\-]*)?(?:19|20)\d{2})|(\d{1,2}/(?:19|20)\d{2})",
    }
    for k, p in pats.items():
        m = re.search(p, t)
        if m:
            r[k] = next(g for g in m.groups() if g).strip(" .,-")


def run(city="bhubaneswar", delay=0.3, workers=4, progress=print, out=None):
    out = Path(out) if out else HERE / "auctions.json"
    listings, seen, page = [], set(), 1
    while True:
        url = f"{BASE}/bank-auctions/{city}" + (f"/{page}" if page > 1 else "")
        html = get(url)
        rows = parse_list(html) if html else []
        new = [r for r in rows if r["Listing ID"] not in seen]
        if not new:
            break
        seen.update(r["Listing ID"] for r in new)
        listings += new
        progress(f"Reading list page {page} ({len(listings)} listings so far)", 0)
        page += 1
        time.sleep(delay)

    if not listings:
        raise RuntimeError("ForeclosureIndia returned no listings (site busy or blocked); kept the old data.")

    def fetch(item):
        time.sleep(delay)
        html = get(item["URL"])
        if not html:
            return {"Scrape Error": "detail page failed"}
        d = parse_detail(html)
        try:
            r = S.post(item["URL"], data={"id": item["Listing ID"]}, timeout=30, headers={
                "X-OCTOBER-REQUEST-HANDLER": "onGetAttachments", "X-OCTOBER-REQUEST-PARTIALS": "",
                "X-Requested-With": "XMLHttpRequest"})
            part = BeautifulSoup(r.json().get("#notice_partial", ""), "html.parser")
            links = [a["href"] for a in part.find_all("a", href=True)]
            if links:
                d["Document Links"] = " | ".join(links)
        except Exception:
            pass
        return d

    with ThreadPoolExecutor(workers) as ex:
        for i, (item, det) in enumerate(zip(listings, ex.map(fetch, listings)), 1):
            item.update(det)
            progress(f"Reading listing details {i}/{len(listings)}", i / max(len(listings), 1))

    for r in listings:
        enrich_vehicle(r)
    now = time.strftime("%d %b %Y, %H:%M")
    prev_ids = {}
    old = out
    if old.exists():
        prev = json.loads(old.read_text(encoding="utf-8"))
        if prev.get("city") == city:
            stamp = prev.get("updated", "earlier")
            prev_ids = {r["Listing ID"]: r.get("First Seen", stamp) for r in prev["rows"]}
    for r in listings:
        r["First Seen"] = prev_ids.get(r["Listing ID"], now)
        r["_new"] = bool(prev_ids) and r["Listing ID"] not in prev_ids

    cols = []
    for r in listings:
        for k in r:
            if k not in cols and not k.startswith("_"):
                cols.append(k)
    data = {"city": city, "columns": cols, "rows": listings, "updated": time.strftime("%d %b %Y, %H:%M:%S")}
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    with open(out.with_suffix(".csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(listings)
    return data


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("city", nargs="?", default="bhubaneswar")
    a = ap.parse_args()
    d = run(a.city, progress=lambda m, f: print(m, flush=True))
    print(f"Done: {len(d['rows'])} listings, {len(d['columns'])} columns")
