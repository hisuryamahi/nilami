"""Scrape baanknet.com vehicle AND property listings (all pages) through the site's own JSON API.

Usage: python baanknet.py [state_id]     (26 = Odisha)
"""
import csv, hashlib, json, re, sys, time
from datetime import datetime, timedelta
from pathlib import Path
import requests

HERE = Path(__file__).parent
SITE = "https://baanknet.com"
OWNER = {1: "1st owner", 2: "2nd owner", 3: "3rd owner", 4: "4th owner"}
TRANS = {1: "Manual", 2: "Automatic"}
LICENSE = {1: "Private", 2: "Commercial"}
COND = {1: "Very Good", 2: "Good", 3: "Average", 4: "Bad"}


def site_url(path):
    """The site only opens detail pages whose URL ends with sha1 of the path."""
    return f"{SITE}{path}/{hashlib.sha1(path.encode()).hexdigest()}"


def ist(v):
    """ISO timestamp (UTC) -> 'dd Mon yyyy, HH:MM' in IST."""
    if not v:
        return None
    try:
        d = datetime.strptime(v[:19], "%Y-%m-%dT%H:%M:%S") + timedelta(hours=5, minutes=30)
        return d.strftime("%d %b %Y, %H:%M")
    except ValueError:
        return v


def day(v):
    try:
        return datetime.strptime(v[:10], "%Y-%m-%d").strftime("%d %b %Y") if v else None
    except ValueError:
        return v


def month(v):
    try:
        return datetime.strptime(v[:10], "%Y-%m-%d").strftime("%b %Y") if v else None
    except ValueError:
        return v


def yn(v):
    return None if v is None else ("Yes" if v else "No")


def flatten(v):
    docs = [d.get("url") for d in v.get("documents") or [] if d.get("url")]
    photos = [p.get("url") for p in v.get("photos") or [] if p.get("url")]
    row = {
        "Listing ID": f"V-{v['vehicleId']}",
        "Asset Kind": "Vehicle",
        "Asset ID": v.get("assetId"),
        "Heading": v.get("vehicleHeading"),
        "Category": "Vehicles",
        "Vehicle Type": v.get("vehicleType"),
        "Brand": v.get("vehicleBrandName"),
        "Model": v.get("vehicleModel"),
        "Variant": v.get("vehicleVariant"),
        "Body Type": v.get("vehicleBodyType"),
        "Color": v.get("vehicleColor"),
        "Fuel": v.get("vehicleFuelType"),
        "Manufacture Date": month(v.get("manufactureDate")),
        "Registration Year": (v.get("registrationYear") or "")[:4] or None,
        "Registration No": v.get("registrationNo"),
        "Chassis No": v.get("chassisNo"),
        "Engine No": v.get("engineNo"),
        "Engine Capacity": v.get("engineCapacity"),
        "Odometer (km)": v.get("odometerReading"),
        "Owner": OWNER.get(v.get("ownerType")),
        "Transmission": TRANS.get(v.get("transmissionType")),
        "License Type": LICENSE.get(v.get("licenseType")),
        "Price": v.get("price"),
        "EMD %": v.get("emdPercentage"),
        "Auction Price": v.get("auctionPrice"),
        "Auction Start": ist(v.get("auctionStartTime")),
        "Auction End": ist(v.get("auctionEndTime")),
        "EMD Start": ist(v.get("emdStartTime")),
        "EMD End": ist(v.get("emdEndTime")),
        "Inspection Start": ist(v.get("inspectionStart")),
        "Inspection End": ist(v.get("inspectionEnd")),
        "Inspection Contact": v.get("inspectionName"),
        "Inspection Mobile": v.get("inspectionMobileNo"),
        "Bank": v.get("bankName"),
        "Borrower Name": v.get("borrowerName"),
        "Possession Type": v.get("possessionType"),
        "Loan Type": v.get("loanType"),
        "State": v.get("repossessionState"),
        "District": v.get("repossessionDistrict"),
        "City": v.get("repossessionCity"),
        "Pincode": v.get("repossessionPincode"),
        "Parking Yard": v.get("parkingYardName"),
        "Yard Address": v.get("parkingYardAddress"),
        "Repossession Date": day(v.get("repossessionDateTime")),
        "NPA Date": day(v.get("npaDate")),
        "Purchase Date": day(v.get("purchaseDate")),
        "Insurance End": day(v.get("insuranceEndDate")),
        "Running": yn(v.get("isRunning")),
        "Accidental": yn(v.get("isAccidental")),
        "Body Condition": COND.get(v.get("bodyCondition")),
        "Keys": yn(v.get("isKeys")),
        "Registration Book": yn(v.get("isRegistrationBook")),
        "Insurance Policy": yn(v.get("isInsurancePolicy")),
        "Tax Book": yn(v.get("isTaxBook")),
        "Fuel in Tank (%)": v.get("fuelInTank"),
        "Description": v.get("description"),
        "Listed On": ist(v.get("createdOn")),
        "Visitors": v.get("visitorCount"),
        "Documents": " | ".join(docs) or None,
        "Photo": photos[0] if photos else None,
        "URL": site_url(f"/vehicle-detail/{v['vehicleId']}"),
        "_start": v.get("auctionStartTime"),
        "_end": v.get("auctionEndTime"),
    }
    return {k: x for k, x in row.items() if x not in (None, "")}


def prop_category(sub, title=""):
    s = (sub or "").lower()
    if s in ("", "others", "other"):
        s = (title or "").lower()
    if re.search(r"\b(truck|bus|car|jeep|tractor|trailer|tipper|bike|scooter|motorcycle|vehicle|regd|chassis|tata|maruti|honda|mahindra|hyundai|toyota|bolero|swift|innova|ashok leyland|eicher|bajaj|hero|tvs|suzuki|nissan|skoda|kia|ford)\b", s) and not re.search(r"land|building|plot|house|flat", s):
        return "Vehicles"
    if "machinery" in s:
        return "Machinery / Other"
    if re.search(r"building|house|flat|office|shop|factory|shed|apartment|villa|hotel|hospital|showroom|complex|godown|bungalow|mall|restaurant|warehouse|residence|dwelling", s):
        return "Buildings (house, flat, commercial)"
    if re.search(r"plot|land", s):
        return "Plots / Land"
    return "Machinery / Other"


def flatten_property(p):
    s = p["_source"]
    pid = s.get("propertyDetailId") or p["_id"]
    unit = s.get("measurementAbb") or ""
    area = s.get("area")
    row = {
        "Listing ID": f"P-{pid}",
        "Asset Kind": "Property",
        "Heading": s.get("propertyHeading"),
        "Category": prop_category(s.get("propertySubType"), s.get("propertyTitle")),
        "Property Type": s.get("propertyType"),
        "Sub Type": s.get("propertySubType"),
        "Price": s.get("propertyPrice"),
        "Area": f"{area} {unit}".strip() if area else None,
        "Built-up Area": s.get("builtUpArea") or None,
        "Ownership": s.get("propertyOwnershipType"),
        "Possession Type": s.get("propertyPossessionType"),
        "Action Type": s.get("propTypeOfAction"),
        "Facing": s.get("facing"),
        "Furnished": s.get("furnishedStatus"),
        "Floor": s.get("floorNumber"),
        "Rooms": s.get("noOfRoom"),
        "Project": s.get("projectName"),
        "Bank": s.get("bankName"),
        "Bank Branch": s.get("departmentName"),
        "Zonal Office": s.get("zonalOfficeName"),
        "Borrower Name": s.get("borrowerName"),
        "Owner Name": s.get("ownerName"),
        "Locality": s.get("locality"),
        "City": s.get("cityName"),
        "District": s.get("districtName"),
        "State": s.get("stateName"),
        "Pincode": s.get("pincode"),
        "Property Address": s.get("borrowerAddress"),
        "Description": s.get("propertyTitle"),
        "Auction Price": s.get("auctionPrice"),
        "Auction Start": ist(s.get("auctionStartTime")),
        "Auction End": ist(s.get("auctionEndTime")),
        "EMD Start": ist(s.get("emdStartTime")),
        "EMD End": ist(s.get("emdEndTime")),
        "Inspection Start": ist(s.get("inspectionStart")),
        "Inspection End": ist(s.get("inspectionEnd")),
        "Inspection Contact": s.get("inspectionName"),
        "Inspection Mobile": s.get("inspectionMobileNo"),
        "Loan Available": yn(s.get("isLoanAvailable")),
        "Listed On": ist(s.get("createdOn")),
        "Unique ID": s.get("propertyUniqueId"),
        "Photo": (s.get("photos") or [None])[0],
        "URL": site_url(f"/property-detail/{pid}"),
        "_start": s.get("auctionStartTime"),
        "_end": s.get("auctionEndTime"),
    }
    return {k: x for k, x in row.items() if x not in (None, "")}


def fetch_all(s, path, search, key, conv, label, progress, limit):
    rows, page, pages = [], 1, 1
    while page <= pages:
        r = s.post(f"{SITE}/api/v1/{path}", timeout=60, json={
            "search": search, "range": "", "sort": {"type": "mostrecent"}, "page": page, "limit": limit})
        r.raise_for_status()
        d = r.json()["data"]
        pages = d.get("totalPages") or 1
        rows += [conv(v) for v in d[key]]
        progress(f"Reading Baanknet {label} page {page}/{pages} ({len(rows)} so far)", 0)
        page += 1
        time.sleep(0.3)
    return rows


def run(state="26", progress=print, out=None, city_id=None):
    out = Path(out) if out else HERE / "baanknet.json"
    state = int(str(state).strip() or 26)
    s = requests.Session()
    s.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
    s.get(f"{SITE}/vehicle-listing?state={state}", timeout=30)
    s.get(f"{SITE}/api/v1/auth/csrf-token", timeout=30)
    rows = fetch_all(s, "vehicle/bidder/listing", {"repossessionStateId": state, **({"repossessionCityId": city_id} if city_id else {})}, "vehicles", flatten, "vehicles", progress, 10)
    rows += fetch_all(s, "property/detail/property-filter", {"stateId": state, **({"cityId": city_id} if city_id else {})}, "data", flatten_property, "properties", progress, 100)

    now = time.strftime("%d %b %Y, %H:%M")
    old = out
    prev_ids = {}
    if old.exists():
        prev = json.loads(old.read_text(encoding="utf-8"))
        if True:
            prev_ids = {x["Listing ID"]: x.get("First Seen", prev.get("updated")) for x in prev["rows"] if "Listing ID" in x}
    for r in rows:
        r["First Seen"] = prev_ids.get(r["Listing ID"], now)
        r["_new"] = bool(prev_ids) and r["Listing ID"] not in prev_ids

    cols = []
    for r in rows:
        for k in r:
            if k not in cols and not k.startswith("_"):
                cols.append(k)
    data = {"city": str(state), "columns": cols, "rows": rows, "updated": time.strftime("%d %b %Y, %H:%M:%S")}
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    with open(out.with_suffix(".csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return data


if __name__ == "__main__":
    d = run(sys.argv[1] if len(sys.argv) > 1 else "26")
    print(f"Done: {len(d['rows'])} listings, {len(d['columns'])} columns")
