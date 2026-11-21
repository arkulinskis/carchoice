"""Cost to own: what a car really costs over the years someone keeps it (value lost, fuel or charging, loan interest,
maintenance, insurance). Used by Components/CostCard (car page) and Pages/Compare. Pure maths in the browser.

The assumptions are the person's own (Dialogs/CostSettings, kept in the browser). Defaults follow their units:
imperial = miles and price per gallon, metric = km and price per litre. Depreciation matches the price check on
saved listings (Listings.py: 12% a year), plus 20% in the first year for a new car. Everything is an estimate and
the pages say so.
"""
import json

from . import fmt, state

KEY = "cost"
MAINT = {"Budget": 700, "Mainstream": 850, "Premium": 1200, "Luxury": 1700, "Exotic": 3500}
MAINT_RISE = 1.08      # maintenance grows ~8% a year as the car ages
EV_MAINT = 0.6         # no oil, fewer brake jobs
FIRST_YEAR = 0.80      # a new car keeps ~80% of its value after year one
YEAR_RATE = 0.88       # then keeps 88% a year (same as the listings price check)
KM_PER_MI = 1.609344
L_PER_GAL = 3.78541


def defaults(units=None):
    imp = (units or fmt.units()) == "imperial"
    return {"years": 5, "new": True, "distance": 12000 if imp else 15000, "fuel": 3.4 if imp else 1.65,
            "power": 0.17 if imp else 0.22, "insurance": 1800 if imp else 1100, "down": 20, "rate": 7.0, "term": 5,
            "units": "imperial" if imp else "metric"}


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


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def kind_of(specs):
    fuel = specs.get("fuel") or []
    if "Electric" in fuel and len(fuel) == 1:
        return "ev"
    if "Plug-in hybrid" in fuel:
        return "phev"
    return "fuel"


def kwh_per_100km(specs):
    battery, rng = _num(specs.get("battery")), _num(specs.get("ev_range"))
    if battery and rng and rng > 20:
        return max(10.0, min(40.0, battery / rng * 100.0 * 1.1))  # +10% charging losses
    return 19.0 if kind_of(specs) == "ev" else 21.0


def _interest(principal, rate, term_years, months):
    """Interest paid in the first `months` months of a fixed-rate loan."""
    if principal <= 0 or rate <= 0 or term_years <= 0:
        return 0.0
    r = rate / 100.0 / 12.0
    n = int(round(term_years * 12))
    pay = principal * r / (1 - (1 + r) ** (-n))
    bal, paid = principal, 0.0
    for _ in range(min(months, n)):
        i = bal * r
        paid += i
        bal -= pay - i
    return paid


def estimate(specs, a=None, price=None):
    """{"price", "lost", "energy", "interest", "maintenance", "insurance", "total", "monthly", "left", "kind",
    "missing": [what couldn't be worked out]} or None when there is no price to start from."""
    a = a or get()
    price = _num(price) if price is not None else _num(specs.get("price"))
    if not price:
        return None
    years = max(1, min(15, int(a.get("years") or 5)))
    imp = a.get("units") == "imperial"
    km = float(a.get("distance") or 0) * (KM_PER_MI if imp else 1)
    fuel_l = float(a.get("fuel") or 0) / (L_PER_GAL if imp else 1)
    power = float(a.get("power") or 0)
    left = price * ((FIRST_YEAR * YEAR_RATE ** (years - 1)) if a.get("new", True) else YEAR_RATE ** years)
    kind = kind_of(specs)
    missing = []
    l100 = _num(specs.get("l100"))
    if kind == "ev":
        energy = km * years * kwh_per_100km(specs) / 100.0 * power
    elif kind == "phev":
        rng = _num(specs.get("ev_range")) or 0
        share = 0.5 if rng >= 60 else (0.35 if rng >= 35 else 0.2)
        elec = km * share * years * kwh_per_100km(specs) / 100.0 * power
        if l100 is None:
            missing.append("fuel use")
            energy = None
        else:
            energy = elec + km * (1 - share) * years * l100 / 100.0 * fuel_l
    elif l100 is None:
        missing.append("fuel use")
        energy = None
    else:
        energy = km * years * l100 / 100.0 * fuel_l
    base = MAINT.get(specs.get("tier") or "", 900) * (EV_MAINT if kind == "ev" else 1)
    start = 0 if a.get("new", True) else 3  # a used car starts older
    maintenance = sum(base * MAINT_RISE ** (start + i) for i in range(years))
    insurance = float(a.get("insurance") or 0) * years
    down = max(0.0, min(100.0, float(a.get("down") or 0)))
    interest = _interest(price * (1 - down / 100.0), float(a.get("rate") or 0), float(a.get("term") or 0), years * 12)
    lost = price - left
    total = lost + (energy or 0) + interest + maintenance + insurance
    return {"price": price, "lost": lost, "energy": energy, "interest": interest, "maintenance": maintenance,
            "insurance": insurance, "total": total, "monthly": total / (years * 12.0), "left": left, "kind": kind,
            "years": years, "missing": missing}


ROWS = [("total", "Total cost to own"), ("monthly", "Per month"), ("lost", "Value lost"), ("energy", "Fuel / charging"),
        ("interest", "Loan interest"), ("maintenance", "Maintenance"), ("insurance", "Insurance")]


def summary_line(a=None):
    """'5 years · new · 15,000 km a year · fuel $1.65/L · power $0.22/kWh · 20% down at 7%'"""
    a = a or get()
    imp = a.get("units") == "imperial"
    dist = fmt.value("number", "", 0, a.get("distance")) + (" mi" if imp else " km")
    parts = [state.plural(int(a.get("years") or 5), "year"), "new" if a.get("new", True) else "used",
             dist + " a year", "fuel %s/%s" % (_money2(a.get("fuel")), "gal" if imp else "L"),
             "power %s/kWh" % _money2(a.get("power")), "insurance %s/yr" % fmt.money(a.get("insurance"))]
    if float(a.get("down") or 0) < 100 and float(a.get("rate") or 0) > 0:
        parts.append("%s%% down, %s%% over %s" % (_trim(a.get("down")), _trim(a.get("rate")), state.plural(int(a.get("term") or 0), "year")))
    else:
        parts.append("paid cash")
    return " · ".join(parts)


def _trim(v):
    v = float(v or 0)
    return str(int(v)) if v == int(v) else ("%.2f" % v).rstrip("0").rstrip(".")


def _money2(v):
    return "$" + ("%.2f" % float(v or 0))
