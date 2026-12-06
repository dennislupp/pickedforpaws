"""Pull live product data (photo, price, list price, exact link) from Amazon's Creators API.

Needs Creators API access (Amazon requires 10 qualifying sales in the past 30 days).
Set two secrets as environment variables, then run before build.py:
    AMZ_CLIENT_ID      Credential ID from Associates Central > Tools > Creators API
    AMZ_CLIENT_SECRET  Credential Secret
Optional: AMZ_TOKEN_URL (defaults to the North America endpoint, credential version 3.1)

Writes:
    asins.json   product slug -> ASIN. Filled once by keyword search; edit it by hand to fix a wrong match.
    amazon.json  slug -> live data + fetched_at timestamp. build.py only shows prices younger than 24 hours.

With no credentials it does nothing and the site builds exactly as before.
"""
import json, os, sys, time, datetime, urllib.request, urllib.error
import re
from data import TAG, P

PRODS = [{"name": p[0], "q": p[1], "slug": re.sub(r"[^a-z0-9]+", "-", p[0].lower()).strip("-")} for p in P]

TOKEN_URL = os.environ.get("AMZ_TOKEN_URL", "https://api.amazon.com/auth/o2/token")
API = "https://creatorsapi.amazon/catalog/v1/"
MARKET = "www.amazon.com"
RES = ["images.primary.large", "itemInfo.title", "offersV2.listings.price", "offersV2.listings.availability",
       "offersV2.listings.isBuyBoxWinner", "offersV2.listings.condition", "offersV2.listings.dealDetails"]


def post(url, body, token=None):
    h = {"Content-Type": "application/json"}
    if token:
        h.update({"Authorization": "Bearer " + token, "x-marketplace": MARKET})
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=h, method="POST")
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:400]
            if e.code == 429 and attempt < 3:  # throttled: back off
                time.sleep(2 * (attempt + 1)); continue
            raise SystemExit(f"Amazon API error {e.code} on {url}: {msg}")


def token():
    t = post(TOKEN_URL, {"grant_type": "client_credentials", "client_id": os.environ["AMZ_CLIENT_ID"],
                         "client_secret": os.environ["AMZ_CLIENT_SECRET"], "scope": "creatorsapi::default"})
    return t["access_token"]


def find_items(obj):
    """Return the list of item dicts wherever the response keeps them (itemResults.items / searchResult.items)."""
    if isinstance(obj, dict):
        if isinstance(obj.get("items"), list) and obj["items"] and isinstance(obj["items"][0], dict) and "asin" in obj["items"][0]:
            return obj["items"]
        for v in obj.values():
            r = find_items(v)
            if r: return r
    elif isinstance(obj, list):
        for v in obj:
            r = find_items(v)
            if r: return r
    return []


def g(d, *path):
    for k in path:
        if isinstance(d, list): d = d[0] if d else None
        if not isinstance(d, dict): return None
        d = d.get(k)
    return d


def money(m):
    """Money object -> (amount float, display string)."""
    if not isinstance(m, dict): return None, None
    m = m.get("money", m)
    amt, disp = m.get("amount"), m.get("displayAmount")
    if amt is None: return None, disp
    return float(amt), disp or f"${float(amt):,.2f}"


def parse(it):
    listings = g(it, "offersV2", "listings") or []
    best = next((l for l in listings if l.get("isBuyBoxWinner")), listings[0] if listings else {})
    price, price_disp = money(g(best, "price"))
    basis, basis_disp = money(g(best, "price", "savingBasis"))
    pct = g(best, "price", "savings", "percentage")
    if pct is None and price and basis and basis > price:
        pct = round(100 * (basis - price) / basis)
    return {
        "asin": it.get("asin"),
        "url": it.get("detailPageURL"),
        "title": g(it, "itemInfo", "title", "displayValue"),
        "img": g(it, "images", "primary", "large", "url"),
        "price": price, "price_disp": price_disp,
        "list_disp": basis_disp if basis and price and basis > price else None,
        "pct": int(pct) if pct else None,
        "avail": g(best, "availability", "message") or g(best, "availability", "type"),
    }


def main():
    if not (os.environ.get("AMZ_CLIENT_ID") and os.environ.get("AMZ_CLIENT_SECRET")):
        print("No Creators API credentials set; skipping live Amazon data.")
        return
    tok = token()
    asins = json.load(open("asins.json")) if os.path.exists("asins.json") else {}

    # 1) find an ASIN once for any product that doesn't have one yet
    for p in PRODS:
        if asins.get(p["slug"]): continue
        r = post(API + "searchItems", {"keywords": p["q"], "searchIndex": "PetSupplies", "itemCount": 1,
                                        "partnerTag": TAG, "marketplace": MARKET, "resources": ["itemInfo.title"]}, tok)
        items = find_items(r)
        if items:
            asins[p["slug"]] = items[0]["asin"]
            print(f"  {p['name']} -> {items[0]['asin']}  ({g(items[0], 'itemInfo', 'title', 'displayValue')})")
        time.sleep(1.1)  # stay under 1 request/second
    json.dump(asins, open("asins.json", "w"), indent=1, sort_keys=True)

    # 2) refresh live data, 10 ASINs per call
    by_asin = {v: k for k, v in asins.items()}
    ids = list(by_asin)
    out, now = {}, datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    for i in range(0, len(ids), 10):
        r = post(API + "getItems", {"itemIds": ids[i:i + 10], "itemIdType": "ASIN", "condition": "New",
                                     "partnerTag": TAG, "marketplace": MARKET, "resources": RES}, tok)
        for it in find_items(r):
            d = parse(it)
            if it.get("asin") in by_asin:
                d["fetched_at"] = now
                out[by_asin[it["asin"]]] = d
        time.sleep(1.1)
    json.dump(out, open("amazon.json", "w"), indent=1, sort_keys=True)
    print(f"Live data for {len(out)} of {len(PRODS)} products, fetched {now}")


if __name__ == "__main__":
    main()
