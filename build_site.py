"""Build the static phone site in public/ from data/. Only the columns in KEEP are published."""
import json, re, time
from pathlib import Path

HERE = Path(__file__).parent
PUB = HERE / "public"
KEEP = """Listing ID|Asset Kind|Category|Heading|Property Details|Asset Category|Asset Type|Property Type|Sub Type|Vehicle Type
Brand|Model|Variant|Body Type|Color|Fuel|Transmission|Manufacture Date|Registration Year|Odometer (km)|Owner|Running|Accidental|Body Condition
Area|Built-up Area|Price|Reserve Price|Reserve Price (list)|EMD|EMD %|Auction Price|Auction Date|Auction Date Time|Auction Start|Auction End
EMD Start|EMD End|Application Deadline|Application Submission Deadline|Possession Type|Institution|Institution Name|Bank
Locality|Asset Location|City|District|State|Listed On|First Seen|Photo|URL""".replace("\n", "|").split("|")
PERSON = re.compile(r"\b(mr|mrs|ms|shri|smt|sri|s/o|w/o|d/o|m/s)\b", re.I)
PHONE = re.compile(r"(?<!\d)(\+?91[\s-]?)?[6-9]\d{9}(?!\d)")
FREE_TEXT = {"Heading", "Property Details", "Locality", "Asset Location"}


def public_row(r):
    out = {k: r[k] for k in KEEP if k in r}
    for k in FREE_TEXT & out.keys():  # drop free text that names a person or carries a phone number
        v = str(out[k])
        if PERSON.search(v) or PHONE.search(v):
            del out[k]
    out.update({k: r[k] for k in ("_new", "_start", "_end") if k in r})
    return out


def build():
    (PUB / "data").mkdir(parents=True, exist_ok=True)
    for src in ("foreclosure", "baanknet"):
        for loc in ("odisha", "delhi", "bangalore"):
            f = HERE / "data" / f"{src}_{loc}.json"
            if not f.exists():
                continue
            d = json.loads(f.read_text(encoding="utf-8"))
            d["rows"] = [public_row(r) for r in d["rows"]]
            d["columns"] = [c for c in d["columns"] if c in KEEP]
            (PUB / "data" / f.name).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    html = (HERE / "template.html").read_text(encoding="utf-8").replace("{{VER}}", time.strftime("%d %b"))
    html = html.replace("<script>", (HERE / "static_shim.html").read_text(encoding="utf-8") + "<script>", 1)
    (PUB / "index.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    build()
    print("Built", PUB)
