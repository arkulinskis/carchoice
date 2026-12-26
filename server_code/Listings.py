"""Listings a member found on marketplaces (their links, kept here instead of in bookmarks), with a simple price check:
for each model, listings in the same currency are put on the same footing (age and mileage) and compared with each
other, so the member can see which one is priced well. Three ads of a model are the least for a verdict; get_comparables
shows every ad behind it. check_listing keeps what the member saw each time they opened an ad (the app never opens ads).

The price check assumes a car loses about 12% of its value per year of age and 3% per 10,000 km. It only compares a
member's own listings with each other; it is a guide, not a valuation.
"""
import datetime as dt
import statistics
from urllib.parse import urlparse

import anvil.server
from anvil.tables import TransactionConflict, app_tables
import anvil.tables as tables

from . import common as C
from . import Cars

STATUSES = ["Watching", "Contacted", "Seen it", "Not for me", "Bought"]
CURRENCIES = ["USD", "CAD", "EUR", "GBP", "AUD"]
YEAR_RATE = 0.88   # value kept per year of age
KM_RATE = 0.03     # value lost per 10,000 km
MAX_LISTINGS = 500
MIN_COMPARE = 3    # ads of one model before there is a verdict or a fair price
MIN_EVERYONE = 8   # anonymous totals: at least this many ads ...
MIN_PEOPLE = 4     # ... from at least this many members
NOT_ENOUGH = "Not enough data"
CHECKS = ["same", "lower", "higher", "gone", "back"]
RECHECK_DAYS = 3   # an ad you haven't opened for this long is on the "look again" list
ACTIVE = ("Watching", "Contacted", "Seen it")
DEAL_MONEY = ["agreed", "doc_fee", "addons", "market_adj", "taxes", "other", "trade_in"]
DEAL_FLAGS = ["deposit", "no_meet", "title", "vin", "rush", "payment", "no_inspect", "history"]


def host(url):
    try:
        h = urlparse(url).netloc.lower()
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def _num(v, lo, hi, name):
    if v in (None, ""):
        return None, None
    try:
        f = float(str(v).replace(",", "").replace(" ", ""))
    except ValueError:
        return None, "%s needs to be a number." % name
    if f < lo or f > hi:
        return None, "%s looks wrong (%s)." % (name, v)
    return (int(f) if f == int(f) else f), None


def _comparable(r):
    return r["car"] is not None and bool(r["price"]) and bool(r["year"]) and r["status"] != "Not for me"


def _factors(year, km, ref_year, ref_km):
    """(age factor, distance factor) that put an ad on the footing of ref_year and ref_km."""
    return YEAR_RATE ** (year - ref_year), 1 + KM_RATE * ((km if km is not None else ref_km) - ref_km) / 10000.0


def score(rows):
    """{listing id: {"ratio", "verdict", "enough", "rank", "of", "fair"}} for listings with a price and a year, grouped by
    model and currency. Under MIN_COMPARE listings there is an order but no verdict and no fair price."""
    groups: dict = {}
    for r in rows:
        if _comparable(r):
            groups.setdefault((r["car"].get_id(), r["currency"] or "USD"), []).append(r)
    out = {}
    for items in groups.values():
        if len(items) < 2:
            continue
        ref_year = statistics.median([r["year"] for r in items])
        kms = [r["km"] for r in items if r["km"] is not None]
        ref_km = statistics.median(kms) if kms else 0
        eq = []
        for r in items:
            fy, fk = _factors(r["year"], r["km"], ref_year, ref_km)
            eq.append((r["price"] * fy * fk, r))
        mid = statistics.median([v for v, _ in eq])
        enough = len(items) >= MIN_COMPARE
        for rank, (v, r) in enumerate(sorted(eq, key=lambda t: t[0]), start=1):
            ratio = v / mid if mid else 1
            verdict = "Good price" if ratio <= 0.93 else ("Pricey" if ratio >= 1.07 else "Fair price")
            fy, fk = _factors(r["year"], r["km"], ref_year, ref_km)
            out[r.get_id()] = {"ratio": round(ratio, 3) if enough else None, "verdict": verdict if enough else NOT_ENOUGH,
                               "enough": enough, "need": MIN_COMPARE, "rank": rank, "of": len(items),
                               "fair": int(round(mid / (fy * fk), -2)) if enough else None}
    return out


def comparables(row, rows):
    """Everything behind one listing's verdict: the member's own ads for the same model and currency, each put on THIS
    ad's year and distance step by step, and the ads left out with the reason."""
    cur, car = row["currency"] or "USD", row["car"]
    out: dict = {"need": MIN_COMPARE, "currency": cur, "ads": [], "left_out": [], "year_pct": 12, "km_pct": 3,
                 "score": score(rows).get(row.get_id())}
    if car is None or not row["price"] or not row["year"]:
        out["why_not"] = [n for n, bad in (("a car from the table", car is None), ("a price", not row["price"]), ("a year", not row["year"])) if bad]
        return out
    ref_km = row["km"]
    for r in rows:
        if r["car"] is None or r["car"] != car:
            continue
        d = {"id": r.get_id(), "title": r["title"] or host(r["url"]), "host": host(r["url"]), "url": r["url"], "price": r["price"],
             "currency": r["currency"] or "USD", "year": r["year"], "km": r["km"], "this": r == row}
        why = ("another currency" if d["currency"] != cur else "no price" if not r["price"] else "no year" if not r["year"]
               else "marked Not for me" if r["status"] == "Not for me" and r != row else "")
        if why:
            out["left_out"].append(dict(d, why=why))
            continue
        fy = YEAR_RATE ** (r["year"] - row["year"])
        both = ref_km is not None and r["km"] is not None
        fk = 1 + KM_RATE * (r["km"] - ref_km) / 10000.0 if both else 1.0
        by_year = r["price"] * fy - r["price"]
        out["ads"].append(dict(d, by_year=int(round(by_year)), by_km=int(round(r["price"] * fy * (fk - 1))) if both else None,
                               same=int(round(r["price"] * fy * fk))))
    out["ads"].sort(key=lambda d: d["same"])
    return out


def everyone(car, currency, year=None, km=None):
    """Anonymous totals: what all members' ads for one model say. Nothing at all under MIN_EVERYONE ads from MIN_PEOPLE people
    (no links, no notes, no exact small counts); at most three ads per person count, each address once."""
    per: dict = {}
    seen, vals = set(), []
    for r in app_tables.listings.search(car=car):
        if r["is_demo"] or not r["price"] or not r["year"] or (r["currency"] or "USD") != currency or r["url"] in seen:
            continue
        who = r["user"].get_id() if r["user"] is not None else ""
        if not who or per.get(who, 0) >= 3:
            continue
        seen.add(r["url"])
        per[who] = per.get(who, 0) + 1
        vals.append((r["price"], r["year"], r["km"]))
    if len(vals) < MIN_EVERYONE or len(per) < MIN_PEOPLE:
        return {"enough": False, "need": MIN_EVERYONE, "people": MIN_PEOPLE}
    ref_year = year or statistics.median([v[1] for v in vals])
    kms = [v[2] for v in vals if v[2] is not None]
    ref_km = km if km is not None else (statistics.median(kms) if kms else 0)
    eq = []
    for p, y, k in vals:
        fy, fk = _factors(y, k, ref_year, ref_km)
        eq.append(p * fy * fk)
    return {"enough": True, "need": MIN_EVERYONE, "people": MIN_PEOPLE, "ads": len(vals), "middle": int(round(statistics.median(eq), -2)),
            "year": int(ref_year), "km": int(round(ref_km, -3)), "currency": currency}


@anvil.server.callable(require_user=True)
def get_comparables(listing_id):
    """The ads behind one listing's price verdict (the member's own), plus the anonymous total of all members."""
    me = C.require_user()
    row = C.row_by_id(app_tables.listings, listing_id)
    if row is None or row["user"] != me:
        return C.fail("That listing isn't yours or no longer exists.")
    rows = list(app_tables.listings.search(user=me))
    out = comparables(row, rows)
    out["everyone"] = everyone(row["car"], row["currency"] or "USD", row["year"], row["km"]) if row["car"] is not None and row["year"] else None
    out["listing"] = _out(row, score(rows))
    return C.ok(**out)


def deal_of(r):
    """The listing's deal check, or None. Safe before the user accepts the schema change (no `deal` column yet)."""
    try:
        d = r["deal"]
    except TransactionConflict:
        raise
    except Exception:
        return None
    return dict(d) if isinstance(d, dict) else None


def clean_deal(data):
    """(deal dict, None) or (None, error) from what the Deal check dialog sent."""
    if not isinstance(data, dict):
        return None, "That deal didn't make sense."
    out: dict = {"seller": "private" if data.get("seller") == "private" else "dealer"}
    names = {"agreed": "The price", "doc_fee": "Doc fee", "addons": "Add-ons", "market_adj": "Market adjustment",
             "taxes": "Taxes and registration", "other": "Other fees", "trade_in": "Trade-in"}
    for k in DEAL_MONEY:
        v, err = _num(data.get(k), 0, 10 ** 8, names[k])
        if err:
            return None, err
        out[k] = v
    out["addons_what"] = C.text(data.get("addons_what"), 200)
    out["flags"] = [f for f in DEAL_FLAGS if f in (data.get("flags") or [])]
    out["updated"] = C.iso(C.now())
    return out, None


def checks_of(me):
    """{listing id: [{"at", "result", "price"}, ...oldest first]} for all of one member's ads; {} before the table exists."""
    t = getattr(app_tables, "listing_checks", None)
    out: dict = {}
    if t is None:
        return out
    for c in sorted(t.search(user=me), key=lambda c: C.iso(c["at"]) or ""):
        if c["listing"] is not None:
            out.setdefault(c["listing"].get_id(), []).append({"at": C.iso(c["at"]), "result": c["result"], "price": c["price"]})
    return out


def _days(iso_or_dt):
    v = iso_or_dt if isinstance(iso_or_dt, dt.datetime) else dt.datetime.fromisoformat(iso_or_dt)
    if v.tzinfo is None:
        v = v.replace(tzinfo=dt.timezone.utc)
    return max(0, (C.now() - v).total_seconds() / 86400.0)


def watch_of(r, checks):
    """What we know about one ad over time: the first price, the change since, gone or back, and whether to look again."""
    first = next((c["price"] for c in checks if c["price"]), None) or r["price"]
    last = checks[-1] if checks else None
    seen = last["at"] if last else C.iso(r["created"])
    active = (r["status"] or "Watching") in ACTIVE
    gone = bool(last and last["result"] == "gone")
    moved = [c for c in checks if c["result"] in ("lower", "higher")]
    return {"checks": checks[-12:], "count": len(checks), "last": seen, "first_price": first, "gone": gone,
            "came_back": any(c["result"] == "back" for c in checks), "change": (r["price"] - first) if first and r["price"] else 0,
            "moves": len(moved), "due": bool(active and seen and _days(seen) >= RECHECK_DAYS), "days": int(_days(r["created"])) if r["created"] else 0}


def _log_check(me, row, result, price):
    t = getattr(app_tables, "listing_checks", None)
    if t is not None:
        t.add_row(user=me, listing=row, at=C.now(), result=result, price=price)


def _out(r, scores, checks=None):
    car = r["car"]
    return {"id": r.get_id(), "url": r["url"], "host": host(r["url"]), "title": r["title"] or host(r["url"]),
            "price": r["price"], "currency": r["currency"] or "USD", "km": r["km"], "year": r["year"],
            "location": r["location"] or "", "seller": r["seller"] or "", "notes": r["notes"] or "",
            "status": r["status"] or "Watching", "created": C.iso(r["created"]),
            "car_id": car.get_id() if car is not None else None,
            "car_name": "%s %s" % (car["make"], car["model"]) if car is not None else "",
            "score": scores.get(r.get_id()), "deal": deal_of(r), "watch": watch_of(r, checks or [])}


def stats_by_car(me):
    rows = list(app_tables.listings.search(user=me))
    scores = score(rows)
    out: dict = {}
    for r in rows:
        if r["car"] is None:
            continue
        d = out.setdefault(r["car"].get_id(), {"count": 0, "best": None})
        d["count"] += 1
        sc = scores.get(r.get_id())
        if sc and sc["rank"] == 1:
            d["best"] = {"id": r.get_id(), "price": r["price"], "currency": r["currency"] or "USD",
                         "verdict": sc["verdict"], "title": r["title"] or host(r["url"])}
    return out


@anvil.server.callable(require_user=True)
def list_listings(car_id=None):
    me = C.require_user()
    rows = list(app_tables.listings.search(user=me))
    scores = score(rows)
    checks = checks_of(me)
    items = [_out(r, scores, checks.get(r.get_id())) for r in rows]
    if car_id:
        items = [i for i in items if i["car_id"] == car_id]
    items.sort(key=lambda i: i["created"] or "", reverse=True)
    cars: dict = {}
    for r in rows:
        if r["car"] is not None:
            cars[r["car"].get_id()] = "%s %s" % (r["car"]["make"], r["car"]["model"])
    return C.ok(listings=items, total=len(rows), cars=sorted(cars.items(), key=lambda t: t[1]),
                statuses=STATUSES, currencies=CURRENCIES)


@anvil.server.callable(require_user=True)
def save_listing(data):
    """Add (no id) or change (with id) one of the member's listings."""
    me = C.require_user()
    if not isinstance(data, dict):
        return C.fail("That listing didn't make sense.")
    url = C.text(data.get("url"), 1000)
    if not url.lower().startswith(("http://", "https://")) or not host(url):
        return C.fail("Paste the full link to the listing (starting with https://).")
    row = None
    if data.get("id"):
        row = C.row_by_id(app_tables.listings, data["id"])
        if row is None or row["user"] != me:
            return C.fail("That listing isn't yours or no longer exists.")
    elif len(app_tables.listings.search(user=me)) >= MAX_LISTINGS:
        return C.fail("You have %d saved listings: delete a few old ones first." % MAX_LISTINGS)
    price, e1 = _num(data.get("price"), 0, 10 ** 8, "Price")
    km, e2 = _num(data.get("km"), 0, 3 * 10 ** 6, "Mileage")
    year, e3 = _num(data.get("year"), 1900, C.now().year + 2, "Year")
    err = e1 or e2 or e3
    if err:
        return C.fail(err)
    car = None
    if data.get("car_id"):
        car = C.row_by_id(app_tables.cars, data["car_id"])
        if car is None:
            return C.fail("That car isn't in the catalogue.")
    currency = data.get("currency") if data.get("currency") in CURRENCIES else "USD"
    status = data.get("status") if data.get("status") in STATUSES else "Watching"
    values: dict = dict(url=url, title=C.text(data.get("title"), 160) or host(url), price=price, currency=currency, km=km,
                  year=int(year) if year is not None else None, location=C.text(data.get("location"), 120),
                  seller=C.text(data.get("seller"), 120), notes=C.text(data.get("notes"), 2000, multiline=True),
                  status=status, car=car, updated=C.now())
    if row is None:
        if C.rate_limited("save_listing", 60, 3600):
            return C.fail("That's a lot of listings in one hour. Try again a little later.")
        row = app_tables.listings.add_row(user=me, created=C.now(), is_demo=False, **values)
        _log_check(me, row, "same", price)
    else:
        old, old_cur = row["price"], row["currency"] or "USD"
        row.update(**values)
        if price and old and price != old and currency == old_cur:
            _log_check(me, row, "lower" if price < old else "higher", price)
    rows = list(app_tables.listings.search(user=me))
    return C.ok(listing=_out(row, score(rows), checks_of(me).get(row.get_id())))


@anvil.server.callable(require_user=True)
@tables.in_transaction
def check_listing(listing_id, result, price=None):
    """The member opened the ad and says what they saw: same, lower or higher (with the new price), gone, back."""
    me = C.require_user()
    row = C.row_by_id(app_tables.listings, listing_id)
    if row is None or row["user"] != me:
        return C.fail("That listing isn't yours or no longer exists.")
    if result not in CHECKS:
        return C.fail("Pick what you saw: same price, new price, gone or back.")
    if getattr(app_tables, "listing_checks", None) is None:
        return C.fail("The price history can't be saved yet: the app's database needs a quick update first.")
    if result in ("lower", "higher") or (result == "back" and price not in (None, "")):
        p, err = _num(price, 1, 10 ** 8, "Price")
        if err or not p:
            return C.fail(err or "Type the new price.")
        old = row["price"]
        if old and result != "back":
            result = "lower" if p < old else ("higher" if p > old else "same")
        row.update(price=p, updated=C.now())
    _log_check(me, row, result, row["price"])
    rows = list(app_tables.listings.search(user=me))
    return C.ok(listing=_out(row, score(rows), checks_of(me).get(row.get_id())))


@anvil.server.callable(require_user=True)
def save_deal(listing_id, data):
    """Save (data = dict) or clear (data = None) the Deal check of one of the member's listings."""
    me = C.require_user()
    row = C.row_by_id(app_tables.listings, listing_id)
    if row is None or row["user"] != me:
        return C.fail("That listing isn't yours or no longer exists.")
    deal = None
    if data is not None:
        deal, err = clean_deal(data)
        if err:
            return C.fail(err)
    try:
        row["deal"] = deal
    except TransactionConflict:
        raise
    except Exception:
        return C.fail("Deal checks can't be saved yet: the app's database needs a quick update first. Please try again later.")
    row["updated"] = C.now()
    return C.ok(deal=deal)


@anvil.server.callable(require_user=True)
def set_listing_status(listing_id, status):
    me = C.require_user()
    row = C.row_by_id(app_tables.listings, listing_id)
    if row is None or row["user"] != me:
        return C.fail("That listing isn't yours or no longer exists.")
    if status not in STATUSES:
        return C.fail("Unknown status.")
    row.update(status=status, updated=C.now())
    return C.ok()


@anvil.server.callable(require_user=True)
def delete_listing(listing_id):
    me = C.require_user()
    row = C.row_by_id(app_tables.listings, listing_id)
    if row is None:
        return C.ok()
    if row["user"] != me:
        return C.fail("That listing isn't yours.")
    for name in ("listing_checks", "inspections"):
        t = getattr(app_tables, name, None)
        if t is not None:
            for x in list(t.search(listing=row)):
                x.delete()
    row.delete()
    return C.ok()


@anvil.server.callable(require_user=True)
def pick_choices():
    """Cars a listing can belong to: the member's five first, then every other model."""
    me = C.require_user()
    mine = [p["car"] for p in sorted(app_tables.picks.search(user=me), key=lambda p: p["rank"] or 0) if p["car"] is not None]
    ids = {c.get_id() for c in mine}
    rest = sorted((r for r in Cars.published() if r.get_id() not in ids), key=lambda r: (r["make"], r["model"]))
    return {"mine": [(c["make"] + " " + c["model"], c.get_id()) for c in mine],
            "all": [(r["make"] + " " + r["model"], r.get_id()) for r in rest]}
