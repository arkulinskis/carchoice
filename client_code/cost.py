"""Cost to own: what a car really costs over the years someone keeps it (value lost, fuel or charging, loan interest,
maintenance, insurance). Used by Components/CostCard (car page) and Pages/Compare. Pure maths in the browser.

The assumptions are the person's own (Dialogs/CostSettings, kept in the browser). Defaults follow their units:
imperial = miles and price per gallon, metric = km and price per litre. Depreciation matches the price check on
saved listings (Listings.py: 12% a year), plus 20% in the first year for a new car. Everything is an estimate and
the pages say so.
"""
import json

from . import carmath, fmt, prefs, state
from .carmath import kind_of  # noqa: F401 (used by the pages as cost.kind_of)

KEY = "cost"
CURRENCIES = {"USD": 1.0, "CAD": 1.4, "EUR": 0.86, "GBP": 0.75, "AUD": 1.5}   # starting rates per US dollar, December 2026: rough, people type today's


def defaults(units=None):
    imp = (units or fmt.units()) == "imperial"
    cur = prefs.get().get("currency")
    cur = cur if cur in CURRENCIES else "USD"
    fx = CURRENCIES[cur]
    return {"years": 5, "new": True, "distance": 12000 if imp else 15000, "fuel": 3.4 if imp else 1.65,
            "power": 0.17 if imp else 0.22, "insurance": int(round((1800 if imp else 1100) * fx, -2)), "down": 20, "rate": 7.0, "term": 5,
            "currency": cur, "fx": fx, "tyre_set": 0, "winter": False, "units": "imperial" if imp else "metric"}


def get():
    """The person's assumptions (their saved ones, or the defaults for their units)."""
    d = defaults()
    try:
        saved = json.loads(state.store_get(KEY) or "{}")
    except Exception:
        saved = {}
    if isinstance(saved, dict) and saved.get("units") == d["units"]:
        for k in d:
            if k in saved and saved[k] is not None:
                d[k] = saved[k]
    return d


def save(a):
    state.store_set(KEY, json.dumps(a))


def forget():
    state.store_set(KEY, "")


def estimate(specs, a=None, price=None):
    """carmath.estimate with the person's own assumptions."""
    return carmath.estimate(specs, a or get(), price)


ROWS = [("total", "Total cost to own"), ("monthly", "Per month"), ("lost", "Value lost"), ("energy", "Fuel / charging"),
        ("interest", "Loan interest"), ("maintenance", "Maintenance"), ("tyres", "Tyres"), ("insurance", "Insurance")]


def summary_line(a=None):
    """'5 years · new · 15,000 km a year · fuel $1.65/L · power $0.22/kWh · 20% down at 7%'"""
    a = a or get()
    imp = a.get("units") == "imperial"
    dist = fmt.value("number", "", 0, a.get("distance")) + (" mi" if imp else " km")
    parts = [state.plural(int(a.get("years") or 5), "year"), "new" if a.get("new", True) else "used",
             dist + " a year", "fuel %s/%s" % (_money2(a.get("fuel"), a), "gal" if imp else "L"),
             "power %s/kWh" % _money2(a.get("power"), a), "insurance %s/yr" % fmt.money(a.get("insurance"), a.get("currency"))]
    if float(a.get("down") or 0) < 100 and float(a.get("rate") or 0) > 0:
        parts.append("%s%% down, %s%% over %s" % (_trim(a.get("down")), _trim(a.get("rate")), state.plural(int(a.get("term") or 0), "year")))
    else:
        parts.append("paid cash")
    if float(a.get("fx") or 1) != 1:
        parts.append("US dollar at %s" % _trim(a.get("fx")))
    if a.get("winter"):
        parts.append("with winter tyres")
    return " · ".join(parts)


def _trim(v):
    v = float(v or 0)
    return str(int(v)) if v == int(v) else ("%.2f" % v).rstrip("0").rstrip(".")


def _money2(v, a):
    return fmt.SYMBOL.get(a.get("currency") or "USD", "$") + ("%.2f" % float(v or 0))
