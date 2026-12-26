"""Recalls and owner complaints from NHTSA (the US road-safety regulator) for one model and model year: free, public
data at api.nhtsa.gov, no key. A free stand-in for paywalled reliability ratings: how often owners filed formal
complaints and what about, plus every safety recall.

Answers are cached for 7 days in the table nhtsa_cache (key, data, fetched). Until the user accepts the schema change
the table may be missing: then nothing is cached and every look-up asks NHTSA again. NHTSA names models its own way
("MODEL 3", "RAV4 HYBRID"), so the model is matched against NHTSA's model list for that make and year first.
"""
import datetime as dt
import re
from collections import Counter
from urllib.parse import quote

import anvil.http
import anvil.server
from anvil.tables import app_tables

from . import common as C

API = "https://api.nhtsa.gov"
CACHE_DAYS = 7
TIMEOUT = 10
MAX_RECALLS = 40
# NHTSA files complaints about some models only under cab names, while recalls use the plain one (checked 2026-12-26: "F-150" gives 0
# complaints for 2021, "F-150 SUPER CREW" and "F-150 REGULAR CAB" both give the same 1,074).
COMPLAINT_NAMES = {"FORD|F150": "F-150 SUPER CREW"}


def _norm(s):
    return re.sub(r"[^A-Z0-9]", "", str(s or "").upper())


def _get(path):
    return anvil.http.request(API + path, json=True, timeout=TIMEOUT)


def _cache_table():
    try:
        return app_tables.nhtsa_cache
    except AttributeError:  # cache table not created yet
        return None


def _cached(key):
    t = _cache_table()
    if t is None:
        return None
    try:
        row = t.get(key=key)
    except Exception:
        return None
    if row is None or not row["fetched"]:
        return None
    fetched = row["fetched"]
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=dt.timezone.utc)
    if (C.now() - fetched).total_seconds() > CACHE_DAYS * 86400:
        return None
    return row["data"]


def _store(key, data):
    t = _cache_table()
    if t is None:
        return
    try:
        row = t.get(key=key)
        if row is None:
            t.add_row(key=key, data=data, fetched=C.now())
        else:
            row.update(data=data, fetched=C.now())
    except Exception as e:
        print("nhtsa cache write failed: %r" % (e,))


def match_model(model, names):
    """The NHTSA model name for our model: the same letters and digits, else the closest one that starts the same."""
    want = _norm(model)
    if not want:
        return None
    by_norm = {_norm(n): n for n in names if n}
    if want in by_norm:
        return by_norm[want]
    # "RAV4 Hybrid" -> "RAV4"; "Model Y Long Range" -> "MODEL Y"
    starts = [(len(k), n) for k, n in by_norm.items() if want.startswith(k) and len(k) >= 2]
    if starts:
        return max(starts)[1]
    longer = [(len(k), n) for k, n in by_norm.items() if k.startswith(want)]
    if longer:
        return min(longer)[1]
    return None


def _date(s):
    """NHTSA recall dates are day/month/year: '05/12/2024' (5 Dec 2024) -> '2024-12-05'."""
    s = str(s or "")
    m = re.match(r"(\d{2})/(\d{2})/(\d{4})", s)
    if m:
        return "%s-%s-%s" % (m.group(3), m.group(2), m.group(1))
    return s[:10]


def _cut(s, n):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[:n - 1].rsplit(" ", 1)[0] + "…"


def _component(s):
    first = str(s or "").split(":")[0].split(",")[0].strip()
    return first.capitalize() if first else "Other"


def fetch(make, model, year):
    """Ask NHTSA. Returns the plain summary dict (raises on network trouble)."""
    matched = None
    try:
        models = _get("/products/vehicle/models?modelYear=%d&make=%s&issueType=c" % (year, quote(make)))
        matched = match_model(model, [m.get("model") for m in (models.get("results") or [])])
    except Exception:
        matched = None
    name = matched or model
    q = "make=%s&model=%s&modelYear=%d" % (quote(make), quote(name), year)
    try:
        rec = _get("/recalls/recallsByVehicle?" + q)
    except anvil.http.HttpError as e:
        if getattr(e, "status", 0) not in (400, 404):
            raise
        rec = {"results": []}  # NHTSA answers 400 for a model it has no table for: nothing on record
    try:
        com = _get("/complaints/complaintsByVehicle?" + q)
    except anvil.http.HttpError as e:
        if getattr(e, "status", 0) not in (400, 404):
            raise  # a server error is not "no complaints" (and must not be cached as that)
        com = {"results": []}
    other = COMPLAINT_NAMES.get("%s|%s" % (_norm(make), _norm(model)))
    if other and not com.get("results"):
        com = _get("/complaints/complaintsByVehicle?make=%s&model=%s&modelYear=%d" % (quote(make), quote(other), year))
    recalls = []
    for r in (rec.get("results") or []):
        recalls.append({"id": str(r.get("NHTSACampaignNumber") or ""), "date": _date(r.get("ReportReceivedDate")),
                        "component": _component(r.get("Component")), "summary": _cut(r.get("Summary"), 420),
                        "consequence": _cut(r.get("Consequence"), 300), "remedy": _cut(r.get("Remedy"), 300),
                        "park": bool(r.get("parkIt")) or bool(r.get("parkOutSide"))})
    recalls.sort(key=lambda x: x["date"], reverse=True)
    results = com.get("results") or []
    comps: Counter = Counter()
    for c in results:
        for part in str(c.get("components") or "").split(","):
            part = part.strip()
            if part:
                comps[_component(part)] += 1
    complaints = {"count": len(results),
                  "crashes": sum(1 for c in results if c.get("crash")),
                  "fires": sum(1 for c in results if c.get("fire")),
                  "injuries": sum(int(c.get("numberOfInjuries") or 0) for c in results),
                  "top": [[k, n] for k, n in comps.most_common(6)],
                  # recalls but no complaints, and NHTSA's complaint list doesn't know the name: that is "we can't tell", never "none"
                  "unknown": not results and bool(recalls) and not matched}
    found = bool(matched) or bool(recalls) or bool(results)  # NHTSA knows the model under our name
    return {"model": name, "matched": found, "recall_count": len(recalls), "recalls": recalls[:MAX_RECALLS],
            "complaints": complaints,
            "url": "https://www.nhtsa.gov/vehicle/%d/%s/%s" % (year, quote(make.upper()), quote(name.upper()))}


@anvil.server.callable
def car_safety(car_id, year):
    """Recalls and complaints for one catalogue car and model year (anyone may ask: public data)."""
    row = C.row_by_id(app_tables.cars, car_id)
    if row is None:
        return C.fail("That car isn't in the catalogue.")
    try:
        year = int(year)
    except (TypeError, ValueError):
        return C.fail("Pick a model year.")
    if year < 1990 or year > C.now().year + 1:
        return C.fail("Pick a model year between 1990 and %d." % (C.now().year + 1))
    make, model = str(row["make"] or ""), str(row["model"] or "")
    key = "%s|%s|%d" % (_norm(make), _norm(model), year)
    data = _cached(key)
    old = data is not None and data["recall_count"] and not data["complaints"]["count"] and "unknown" not in data["complaints"]
    if data is not None and not old:   # old = saved before the app could tell "none" from "filed under another name"
        return C.ok(year=year, cached=True, **data)
    if C.rate_limited("car_safety", 40, 3600):
        return C.fail("That's a lot of look-ups in one hour. Try again a little later.")
    try:
        data = fetch(make, model, year)
    except Exception:
        return C.fail("NHTSA didn't answer just now. Try again in a minute, or look it up on nhtsa.gov.")
    _store(key, data)
    return C.ok(year=year, cached=False, **data)
