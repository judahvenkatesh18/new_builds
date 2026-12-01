import json, re, math, time, datetime, pathlib, requests

TODAY = datetime.date.today().isoformat()
URLS = ["https://www.daft.ie/new-homes-for-sale/athlone-westmeath",
        "https://www.daft.ie/new-homes-for-sale/athlone-and-surrounds-westmeath/houses"]
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
     "Accept-Language": "en-IE,en;q=0.9"}
OUT = pathlib.Path(".")

def num(s):
    m = re.search(r"[\d,]+", str(s or ""))
    return int(m.group().replace(",", "")) if m else None

def golden_island():
    r = requests.get("https://nominatim.openstreetmap.org/search", headers={"User-Agent": "athlone-tracker"},
                     params={"q": "Golden Island Shopping Centre, Athlone", "format": "json", "limit": 1}, timeout=30)
    d = r.json()
    return (float(d[0]["lat"]), float(d[0]["lon"])) if d else None

def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, [a[0], a[1], b[0], b[1]])
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return round(12742 * math.asin(math.sqrt(h)), 1)

def fetch(url):
    r = requests.get(url, headers=H, timeout=30)
    r.raise_for_status()
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', r.text, re.S)
    return json.loads(m.group(1))["props"]["pageProps"]["listings"]

gi = golden_island()
homes = {}
for u in URLS:
    for item in fetch(u):
        l = item.get("listing", item)
        pt = (l.get("point") or {}).get("coordinates")  # [lon, lat]
        dist = km(gi, (pt[1], pt[0])) if gi and pt else None
        pub = l.get("publishDate")
        posted = datetime.datetime.fromtimestamp(pub/1000).date().isoformat() if isinstance(pub, (int, float)) else None
        for s in (l.get("subUnits") or [l]):
            hid = str(s.get("id"))
            homes[hid] = {
                "id": hid, "scheme": l.get("title") or l.get("seller", {}).get("name"),
                "address": s.get("title") or l.get("title"),
                "price": num(s.get("price")), "beds": num(s.get("numBedrooms")),
                "baths": num(s.get("numBathrooms")), "type": s.get("propertyType"),
                "ber": (s.get("ber") or {}).get("rating"),
                "area_m2": num((s.get("floorArea") or {}).get("value")),
                "distance_km": dist, "date_posted": posted,
                "url": "https://www.daft.ie" + (s.get("seoFriendlyPath") or l.get("seoFriendlyPath") or ""),
            }
    time.sleep(3)

old = {}
p = OUT / "listings.json"
if p.exists():
    old = {h["id"]: h for h in json.loads(p.read_text())["homes"]}
for h in homes.values():
    h["first_seen"] = old.get(h["id"], {}).get("first_seen", TODAY)

changes = {"date": TODAY,
           "new": [h for i, h in homes.items() if i not in old],
           "removed": [h for i, h in old.items() if i not in homes],
           "price_changes": [{"id": i, "address": h["address"], "old": old[i]["price"], "new": h["price"]}
                             for i, h in homes.items() if i in old and old[i]["price"] != h["price"]]}
p.write_text(json.dumps({"updated": TODAY, "homes": list(homes.values())}, indent=1))
(OUT / "changes.json").write_text(json.dumps(changes, indent=1))
hist = OUT / "history"; hist.mkdir(exist_ok=True)
(hist / f"{TODAY}.json").write_text(json.dumps(list(homes.values())))
print(len(homes), "homes;", len(changes["new"]), "new;", len(changes["removed"]), "removed")
