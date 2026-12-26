"""From the five to one car: the page after sign-in (the next step), the inspection-day checklist, the negotiation sheet.

    get_home()                        where this member stands and what to do next
    inspection_for(kind, id, year)    a checklist to fill in: the car, NHTSA's points for that year, what was saved before
    save_inspection(key, data)        merges ticks from a phone that was offline (the newest answer per point wins)
    get_sheet / save_sheet            opening offer, walk-away price and reasons, from numbers the member can see

Photos of an inspection never come here: they stay on the phone (cc-kit.js).
Paid part (lifetime_config): the negotiation sheet, for the second ad on. The first one is free.
"""
import json
import re

import anvil.server
import anvil.tables as tables
from anvil.tables import TransactionConflict, app_tables

from . import Cars, Lifetime, Listings, Safety, Shortlist
from . import carmath, checklist
from . import common as C

MAX_INSPECTIONS = 60
KEY = re.compile(r"^[a-z0-9:_\[\],\-]{3,80}$", re.I)


# ---------------------------------------------------------------- the page after sign-in
def _brief(i):
    w = i["watch"]
    return {k: i[k] for k in ("id", "title", "url", "host", "price", "currency", "year", "km", "car_id", "car_name", "status", "score", "deal")} | {
        "gone": w["gone"], "came_back": w["came_back"], "change": w["change"], "last": w["last"], "due": w["due"]}


@anvil.server.callable(require_user=True)
def get_home():
    me = C.require_user()
    base = Shortlist._out(me)
    rows = list(app_tables.listings.search(user=me))
    scores, checks = Listings.score(rows), Listings.checks_of(me)
    ads = [_brief(Listings._out(r, scores, checks.get(r.get_id()))) for r in rows]
    seen = {x["listing"].get_id(): checklist.summary((x["data"] or {}).get("ticks"))
            for x in _table("inspections", user=me) if x["listing"] is not None}
    sheets = {r.get_id() for r in rows if sheet_of(r)}
    live = [a for a in ads if a["status"] in Listings.ACTIVE and not a["gone"]]
    for a in ads:
        a["inspected"], a["sheet"] = seen.get(a["id"]), a["id"] in sheets
        a["steps"] = 1 + bool(a["score"] and a["score"]["enough"]) + bool(a["inspected"]) + bool(a["sheet"])
    bought = next((a for a in ads if a["status"] == "Bought"), None)
    # the ad to work on: the furthest along, then the best priced for its age, then the newest
    focus = sorted(live, key=lambda a: (-a["steps"], (a["score"] or {}).get("ratio") or 9))[0] if live else None
    picks = base["picks"]
    if bought:
        step, focus = "bought", bought
    elif not picks and not live:
        step = "pick"
    elif not live:
        step = "one_more" if len(picks) == 1 else "find"
    elif focus is None or focus["sheet"]:
        step = "agree"
    elif focus["inspected"]:
        step = "offer"
    elif focus["score"] and focus["score"]["enough"]:
        step = "inspect"
    else:
        step = "more_ads"
    done = {"pick": bool(picks), "find": bool(ads), "check": any(a["score"] and a["score"]["enough"] for a in ads),
            "inspect": bool(seen), "offer": bool(sheets)}
    couple = [{"token": x["token"], "a_done": bool(x["a_done"]), "b_done": bool(x["b_done"])}
              for x in _table("couples", user=me) if not x["ended"]]
    same = len([a for a in live if focus and a["car_id"] and a["car_id"] == focus["car_id"]])
    return C.ok(picks=picks, max=base["max"], prefs=base["prefs"], step=step, focus=focus, done=done, ads=len(ads), same=same,
                need=Listings.MIN_COMPARE, due=sorted([a for a in ads if a["due"]], key=lambda a: a["last"] or "")[:8],
                couple=couple[-1] if couple else None)


def _table(name, **q):
    """The rows of a table that may not exist yet (new in December 2026: the schema has to be accepted first)."""
    t = getattr(app_tables, name, None)
    return [] if t is None else list(t.search(**q))


# ---------------------------------------------------------------- inspection day
def _points(car, year):
    """NHTSA's recalls and complaint counts for this model and year. Never invented: says when there is no answer."""
    if car is None or not year:
        return {"state": "none", "points": []}
    r = Safety.car_safety(car.get_id(), year)
    if not r.get("ok"):
        return {"state": "down", "points": []}
    return {"state": "ok" if (r["recall_count"] or r["complaints"]["count"]) else "empty", "points": checklist.points_from(r),
            "complaints": None if r["complaints"].get("unknown") else r["complaints"]["count"], "recalls": r["recall_count"], "url": r["url"], "name": r["model"], "year": r["year"]}


@anvil.server.callable
def inspection_for(kind, item_id=None, year=None):
    """kind "listing" (the member's own ad) or "car" (anyone, for a model and year). Everything the page needs to go on offline."""
    if kind == "listing":
        me = C.require_user()
        row = C.row_by_id(app_tables.listings, item_id)
        if row is None or row["user"] != me:
            return C.fail("That listing isn't yours or no longer exists.")
        car, yr, key, name = row["car"], row["year"], "l:" + row.get_id(), row["title"] or "This car"
        if car is not None:
            name = "%s %s %s" % (yr or "", car["make"], car["model"])
        extra = {"title": row["title"] or "", "url": row["url"], "currency": row["currency"] or "USD", "price": row["price"]}
    elif kind == "car":
        car = C.row_by_id(app_tables.cars, item_id)
        if car is None:
            return C.fail("That car isn't in the catalogue.")
        try:
            yr = int(year) if year else None
        except (TypeError, ValueError):
            yr = None
        key, extra = "c:%s:%s" % (car.get_id(), yr or 0), {"currency": "USD"}
        name = ("%s %s %s" % (yr or "", car["make"], car["model"]))
    else:
        return C.fail("Pick a car first.")
    me, saved = C.me(), None
    if me is not None:
        x = next(iter(_table("inspections", user=me, key=key)), None)
        saved = x["data"] if x is not None else None
    return C.ok(key=key, name=C.text(name, 120), year=yr, nhtsa=_points(car, yr), saved=saved, **extra)


def _clean_ticks(d):
    """{key: {"s": state, "n": note, "c": cost, "t": time}} from the phone, every value checked."""
    out: dict = {}
    for k, t in list((d or {}).items())[:80]:
        if not isinstance(t, dict) or t.get("s") not in checklist.STATES + ("",):
            continue
        cost = t.get("c")
        cost = cost if isinstance(cost, (int, float)) and 0 <= cost <= 10 ** 6 else None
        at = t.get("t")
        label = C.text(t.get("l"), 80) if str(k) not in checklist.TITLES else ""
        out[str(k)[:60]] = {"s": t["s"], "n": C.text(t.get("n"), 300), "c": cost, "t": at if isinstance(at, (int, float)) else 0, "l": label}
    return out


@anvil.server.callable(require_user=True)
@tables.in_transaction
def save_inspection(key, data):
    me = C.require_user()
    if getattr(app_tables, "inspections", None) is None:
        return C.fail("Inspections can't be saved yet: the app's database needs a quick update first. Your ticks stay on this device.")
    if not isinstance(data, dict) or not KEY.match(str(key or "")) or len(json.dumps(data)) > 60000:
        return C.fail("That inspection didn't make sense.")
    listing = car = None
    if key.startswith("l:"):
        listing = C.row_by_id(app_tables.listings, key[2:])
        if listing is None or listing["user"] != me:
            return C.fail("That listing isn't yours or no longer exists.")
        car = listing["car"]
    elif key.startswith("c:"):
        car = C.row_by_id(app_tables.cars, key[2:].rsplit(":", 1)[0])
    ticks = _clean_ticks(data.get("ticks"))
    mine = list(app_tables.inspections.search(user=me, key=key))
    if mine:
        row = mine[0]
        old = dict((row["data"] or {}).get("ticks") or {})
        for k, t in ticks.items():
            if k not in old or t["t"] >= (old[k].get("t") or 0):
                old[k] = t
        ticks = old
    elif len(app_tables.inspections.search(user=me)) >= MAX_INSPECTIONS:
        return C.fail("You have %d inspections: delete an old one first." % MAX_INSPECTIONS)
    else:
        row = app_tables.inspections.add_row(user=me, key=key, listing=listing, car=car, created=C.now())
    year = data.get("year")
    was = (row["data"] or {}) if mine else {}
    nt = data.get("note_t") if isinstance(data.get("note_t"), (int, float)) else 0
    out = {"ticks": ticks, "note": C.text(data.get("note"), 1500, multiline=True), "note_t": nt}
    if (was.get("note_t") or 0) > nt:   # a phone that was offline must not put an older note back
        out["note"], out["note_t"] = was.get("note") or "", was["note_t"]
    row.update(data=out, name=C.text(data.get("name"), 120), year=int(year) if isinstance(year, (int, float)) and 1900 < year < 2100 else None,
               updated=C.now())
    return C.ok(data=out, summary=checklist.summary(ticks))


@anvil.server.callable(require_user=True)
def list_inspections():
    me = C.require_user()
    rows = sorted(_table("inspections", user=me), key=lambda x: C.iso(x["updated"]) or "", reverse=True)
    return C.ok(inspections=[{"id": x.get_id(), "key": x["key"], "name": x["name"] or "A car", "year": x["year"], "updated": C.iso(x["updated"]),
                              "summary": checklist.summary((x["data"] or {}).get("ticks"))} for x in rows])


@anvil.server.callable(require_user=True)
def delete_inspection(inspection_id):
    me = C.require_user()
    t = getattr(app_tables, "inspections", None)
    row = C.row_by_id(t, inspection_id) if t is not None else None
    if row is not None and row["user"] == me:
        row.delete()
    return C.ok()


# ---------------------------------------------------------------- negotiation sheet
def sheet_of(r):
    """The saved sheet of an ad, or None (also before the new column is accepted)."""
    try:
        d = r["sheet"]
    except TransactionConflict:
        raise
    except Exception:
        return None
    return dict(d) if isinstance(d, dict) else None


def _may(me, row, rows):
    """Is this ad's sheet open to this member? Unlocked, or it is their one free sheet."""
    if Lifetime.unlocked(me):
        return True
    return not any(r != row and sheet_of(r) for r in rows)


def _problems(me, row):
    """What the member ticked as a problem on inspection day, with their own cost guess."""
    x = next(iter(_table("inspections", user=me, key="l:" + row.get_id())), None)
    ticks = ((x["data"] or {}).get("ticks") or {}) if x is not None else {}
    out = []
    for k, t in ticks.items():
        if t.get("s") == "bad":
            out.append({"key": k, "title": checklist.problem(k, t.get("l")), "note": t.get("n") or "", "cost": t.get("c"),
                        "stop": k in checklist.STOPPERS})
    return out, (checklist.summary(ticks) if x is not None else None)


def _reasons(item, comp, problems, checks, money):
    """Plain facts to say out loud. Each comes from something the member saved; nothing is claimed that they can't show."""
    out = []
    ads = [a for a in comp["ads"] if not a["this"]]
    lower = [a for a in ads if a["same"] < (item["price"] or 0)]
    if len(ads) >= 1 and lower:
        out.append("%d of the %d other %s ads I saved ask less once age and distance are evened out." % (len(lower), len(ads), item["car_name"]))
    if lower:
        a = lower[0]
        out.append("For example a %s%s at %s asks %s." % (a["year"], (" with %s km" % format(int(a["km"]), ",")) if a["km"] is not None else "",
                                                          a["host"], money(a["price"])))
    kms = sorted(a["km"] for a in ads if a["km"] is not None)
    if len(kms) >= 2 and item["km"] is not None and item["km"] > kms[len(kms) // 2] * 1.15:
        out.append("It has %s km, more than most of the others." % format(int(item["km"]), ","))
    for p in problems:
        if not p["stop"]:
            out.append("Found on inspection: %s%s%s." % (p["title"], (", " + p["note"].strip().rstrip(".")) if p["note"].strip() else "",
                                                         (" (about %s to put right, my estimate)" % money(p["cost"])) if p["cost"] else ""))
    w = item["watch"]
    if w["days"] >= 21:
        out.append("I first saved this ad %d days ago and it is still for sale." % w["days"])
    if w["change"] < 0:
        out.append("The asking price already came down by %s since I saved it." % money(-w["change"]))
    if w["came_back"]:
        out.append("The ad went away and came back: may I ask what happened with the first buyer?")
    return out


def _sheet(me, row, rows, saved):
    item = Listings._out(row, Listings.score(rows), Listings.checks_of(me).get(row.get_id()))
    comp = Listings.comparables(row, rows)
    problems, insp = _problems(me, row)
    prefs = Shortlist.prefs_of(me)
    deal = item["deal"] or {}
    fees = sum(deal.get(k) or 0 for k in ("doc_fee", "taxes", "other"))
    same_cur = (prefs.get("currency") or "USD") == item["currency"]
    budget = saved.get("budget") or (prefs.get("budget") if same_cur else None)
    fair = (item["score"] or {}).get("fair")
    repairs = sum(p["cost"] or 0 for p in problems)
    if saved.get("repairs") is not None:
        repairs = saved["repairs"]
    plan = carmath.negotiate(item["price"], fair, repairs, saved.get("room", 5), budget, fees)
    sym = {"USD": "$", "CAD": "CA$", "EUR": "€", "GBP": "£", "AUD": "A$"}[item["currency"]]

    def money(v):
        return sym + format(int(round(v)), ",")
    return {"listing": item, "plan": plan, "reasons": _reasons(item, comp, problems, item["watch"], money), "problems": problems,
            "inspection": insp, "fair": fair, "of": (item["score"] or {}).get("of") or len(comp["ads"]), "need": Listings.MIN_COMPARE,
            "ads": comp["ads"], "fees": fees, "budget": budget, "repairs": repairs, "room": saved.get("room", 5), "extra": saved.get("extra") or ""}


@anvil.server.callable(require_user=True)
def get_sheet(listing_id):
    me = C.require_user()
    row = C.row_by_id(app_tables.listings, listing_id)
    if row is None or row["user"] != me:
        return C.fail("That listing isn't yours or no longer exists.")
    rows = list(app_tables.listings.search(user=me))
    title = row["title"] or Listings.host(row["url"])
    if not row["price"]:
        return C.ok(need_price=True, title=title, id=row.get_id())
    if not _may(me, row, rows):
        return C.ok(locked=True, title=title, id=row.get_id())
    saved = sheet_of(row)
    if saved is None and not Lifetime.unlocked(me):  # tell people before the one free sheet is used
        return C.ok(offer_free=True, title=title, id=row.get_id())
    return C.ok(sheet=_sheet(me, row, rows, saved or {}))


@anvil.server.callable(require_user=True)
@tables.in_transaction
def save_sheet(listing_id, data):
    """data: {"room": 0-20, "budget": n|None, "repairs": n|None (None = add up the inspection), "extra": text}"""
    me = C.require_user()
    row = C.row_by_id(app_tables.listings, listing_id)
    if row is None or row["user"] != me:
        return C.fail("That listing isn't yours or no longer exists.")
    rows = list(app_tables.listings.search(user=me))
    if not _may(me, row, rows):
        return dict(C.fail("Your free sheet is on another ad. The buying kit opens one for every ad."), locked=True)
    data = data if isinstance(data, dict) else {}
    clean: dict = {"at": C.iso(C.now()), "extra": C.text(data.get("extra"), 1000, multiline=True)}
    for k, hi, name in (("room", 20, "The room to open with"), ("budget", 10 ** 8, "Your most, all in"), ("repairs", 10 ** 7, "Repairs")):
        v, err = Listings._num(data.get(k), 0, hi, name)
        if err:
            return C.fail(err)
        if v is not None:
            clean[k] = v
    try:
        row["sheet"] = clean
    except TransactionConflict:
        raise
    except Exception:
        return C.fail("Sheets can't be saved yet: the app's database needs a quick update first.")
    return C.ok(sheet=_sheet(me, row, rows, clean))
