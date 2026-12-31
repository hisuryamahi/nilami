"""OLX car listings: turns a JSON export (made in your own browser, see olx_snippet.js) into app data.

OLX blocks scripts, so this does NOT fetch anything from OLX itself.
"""
import csv, json, time
from datetime import datetime
from pathlib import Path


def param(item, key):
    for p in item.get("parameters") or []:
        if p.get("key") == key:
            return p.get("value_name") or p.get("value")
    return None


def param_by_name(item, name):
    for p in item.get("parameters") or []:
        if p.get("key_name") == name:
            return p.get("value_name") or p.get("value")
    return None


def posted(v):
    try:
        return datetime.fromisoformat(v).strftime("%d %b %Y, %H:%M")
    except (TypeError, ValueError):
        return v


def flatten(it):
    loc = it.get("locations_resolved") or {}
    price = ((it.get("price") or {}).get("value") or {}).get("raw")
    km = param_by_name(it, "KM driven") or param(it, "mileage")
    row = {
        "Listing ID": f"O-{it['id']}",
        "Title": it.get("title"),
        "Category": "Vehicles",
        "Brand": param_by_name(it, "Brand") or param(it, "make"),
        "Model": param_by_name(it, "Model") or param(it, "model"),
        "Variant": param_by_name(it, "Variant") or param(it, "variant"),
        "Year": param_by_name(it, "Year") or param(it, "year"),
        "Fuel": param_by_name(it, "Fuel"),
        "Transmission": param_by_name(it, "Transmission"),
        "KM Driven": int(str(km).replace(",", "")) if str(km or "").replace(",", "").isdigit() else km,
        "Owners": param_by_name(it, "No. of Owners"),
        "Body Type": it.get("car_body_type"),
        "Price": price,
        "Locality": loc.get("SUBLOCALITY_LEVEL_1_name"),
        "City": loc.get("ADMIN_LEVEL_3_name"),
        "State": loc.get("ADMIN_LEVEL_1_name"),
        "Posted": posted(it.get("created_at")),
        "Seller": it.get("user_name"),
        "Seller Type": "Dealer" if it.get("is_business") else "Individual",
        "Certified": "Yes" if it.get("certified_car") else None,
        "KYC Verified": "Yes" if it.get("is_kyc_verified_user") else None,
        "Photos": len(it.get("images") or []),
        "Description": (it.get("description") or "").strip(),
        "URL": f"https://www.olx.in/item/car-iid-{it['id']}",
    }
    return {k: v for k, v in row.items() if v not in (None, "")}


def import_items(items, out):
    out = Path(out)
    rows, seen = [], set()
    for it in items:
        if "id" in it and it["id"] not in seen:
            seen.add(it["id"])
            rows.append(flatten(it))
    now = time.strftime("%d %b %Y, %H:%M")
    prev_ids = {}
    if out.exists():
        prev = json.loads(out.read_text(encoding="utf-8"))
        prev_ids = {r["Listing ID"]: r.get("First Seen", prev.get("updated")) for r in prev["rows"]}
    for r in rows:
        r["First Seen"] = prev_ids.get(r["Listing ID"], now)
        r["_new"] = bool(prev_ids) and r["Listing ID"] not in prev_ids
    cols = []
    for r in rows:
        for k in r:
            if k not in cols and not k.startswith("_"):
                cols.append(k)
    data = {"columns": cols, "rows": rows, "updated": time.strftime("%d %b %Y, %H:%M:%S")}
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    with open(out.with_suffix(".csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return data
