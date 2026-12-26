"""Shared arithmetic, used by the pages AND by the server (no browser, no database in here): cost to own, winter score,
winter range of an electric car, opening offer and walk-away price.

Every number that isn't the person's own is a constant at the top with where it comes from, because the pages show them.
A missing figure gives "no score" or "no range", never a guess. Data is metric; money is in the person's currency.
"""

# ---------------------------------------------------------------- cost to own
MAINT = {"Budget": 700, "Mainstream": 850, "Premium": 1200, "Luxury": 1700, "Exotic": 3500}   # US dollars a year, estimate
MAINT_RISE = 1.08      # maintenance grows ~8% a year as the car ages
EV_MAINT = 0.6         # no oil, fewer brake jobs
FIRST_YEAR = 0.80      # a new car keeps ~80% of its value after year one
YEAR_RATE = 0.88       # then keeps 88% a year (same as the listings price check)
KM_PER_MI = 1.609344
L_PER_GAL = 3.78541
# how far the real bill may sit from the estimate, each way
SPREAD_YEAR, SPREAD_FIRST = 0.03, 0.05   # value kept: 85 to 91% a year, 75 to 85% in the first
SPREAD_ENERGY, SPREAD_MAINT, SPREAD_TYRES = 0.15, 0.30, 0.20
TYRE_KM = 60000        # one set of tyres lasts about this far

# One set of four winter tyres in Canadian dollars: our rough estimate per size class, from Canadian shop prices seen in
# December 2026 (sets of four between about $500 and $1,450, before fitting). People can type their own quote.
TYRE_SET_CAD = {"Mini": 650, "Small": 750, "Compact": 900, "Midsize": 1100, "Large": 1300}
TYRE_PICKUP_CAD = 1400
CAD_PER_USD = 1.4      # only used to turn the tyre estimate into dollars; pages let people change their own rate


def num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def kind_of(specs):
    fuel = specs.get("fuel") or []
    if "Electric" in fuel and len(fuel) == 1:
        return "ev"
    if "Plug-in hybrid" in fuel:
        return "phev"
    return "fuel"


def kwh_per_100km(specs):
    battery, rng = num(specs.get("battery")), num(specs.get("ev_range"))
    if battery and rng and rng > 20:
        return max(10.0, min(40.0, battery / rng * 100.0 * 1.1))  # +10% charging losses
    return 19.0 if kind_of(specs) == "ev" else 21.0


def tyre_set_cad(specs):
    """Our estimate for one set of tyres in Canadian dollars, or None when the size class isn't known."""
    if specs.get("body") == "Pickup":
        return TYRE_PICKUP_CAD
    return TYRE_SET_CAD.get(specs.get("size") or "")


def interest(principal, rate, term_years, months):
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


def estimate(specs, a, price=None):
    """What a car costs over the years someone keeps it. a = assumptions (cost.defaults()); price in the person's own
    currency, or None for the base price (US dollars x a["fx"]). None when there is no price to start from.
    "low"/"high" = the same sum with every estimated part at its kind and its unkind end."""
    fx = float(a.get("fx") or 1)
    base = num(specs.get("price"))
    price = num(price) if price is not None else (base * fx if base else None)
    if not price:
        return None
    years = max(1, min(15, int(a.get("years") or 5)))
    imp = a.get("units") == "imperial"
    km = float(a.get("distance") or 0) * (KM_PER_MI if imp else 1)
    fuel_l = float(a.get("fuel") or 0) / (L_PER_GAL if imp else 1)
    power = float(a.get("power") or 0)
    new = a.get("new", True)

    def kept(first, year):
        return (first * year ** (years - 1)) if new else year ** years
    left = price * kept(FIRST_YEAR, YEAR_RATE)
    left_hi = price * kept(FIRST_YEAR + SPREAD_FIRST, YEAR_RATE + SPREAD_YEAR)
    left_lo = price * kept(FIRST_YEAR - SPREAD_FIRST, YEAR_RATE - SPREAD_YEAR)
    kind = kind_of(specs)
    missing = []
    l100 = num(specs.get("l100"))
    energy = None
    if kind == "ev":
        energy = km * years * kwh_per_100km(specs) / 100.0 * power
    elif l100 is None:
        missing.append("fuel use")
    elif kind == "phev":
        rng = num(specs.get("ev_range")) or 0
        share = 0.5 if rng >= 60 else (0.35 if rng >= 35 else 0.2)
        energy = (km * share * years * kwh_per_100km(specs) / 100.0 * power
                  + km * (1 - share) * years * l100 / 100.0 * fuel_l)
    else:
        energy = km * years * l100 / 100.0 * fuel_l
    upkeep = MAINT.get(specs.get("tier") or "", 900) * fx * (EV_MAINT if kind == "ev" else 1)
    start = 0 if new else 3  # a used car starts older
    maintenance = sum(upkeep * MAINT_RISE ** (start + i) for i in range(years))
    cad = tyre_set_cad(specs)
    one_set = float(a.get("tyre_set") or 0) or ((cad / CAD_PER_USD * fx) if cad else 0)
    if not one_set:
        missing.append("tyre size")
    tyres = one_set * km * years / TYRE_KM + (one_set if a.get("winter") else 0)
    insurance = float(a.get("insurance") or 0) * years
    down = max(0.0, min(100.0, float(a.get("down") or 0)))
    loan = interest(price * (1 - down / 100.0), float(a.get("rate") or 0), float(a.get("term") or 0), years * 12)
    lost = price - left
    fixed = loan + insurance
    total = lost + (energy or 0) + maintenance + tyres + fixed
    low = (price - left_hi) + (energy or 0) * (1 - SPREAD_ENERGY) + maintenance * (1 - SPREAD_MAINT) + tyres * (1 - SPREAD_TYRES) + fixed
    high = (price - left_lo) + (energy or 0) * (1 + SPREAD_ENERGY) + maintenance * (1 + SPREAD_MAINT) + tyres * (1 + SPREAD_TYRES) + fixed
    return {"price": price, "lost": lost, "energy": energy, "interest": loan, "maintenance": maintenance, "tyres": tyres,
            "insurance": insurance, "total": total, "low": low, "high": high, "monthly": total / (years * 12.0),
            "left": left, "kind": kind, "years": years, "missing": missing}


def aged_value(price, age):
    """(low, middle, high) for a car that cost `price` new, `age` years later: the app's ageing rule and its spread."""
    if not price or age is None or age < 0:
        return None
    if age == 0:
        return price, price, price
    return tuple(price * (FIRST_YEAR + s * SPREAD_FIRST) * (YEAR_RATE + s * SPREAD_YEAR) ** (age - 1) for s in (-1, 0, 1))


# ---------------------------------------------------------------- winter score
WINTER_LAW = {"line": "Québec: winter tires are required from 1 December to 15 March.",
              "url": "https://saaq.gouv.qc.ca/en/road-safety/modes-transportation/automobile/winter-driving", "seen": "26 December 2026"}
CLEAR_LO, CLEAR_HI = 120.0, 220.0     # mm: no points at or under the first, all four at or over the second
TYRE_LO, TYRE_HI = 700.0, 1400.0      # CAD a set: both points at or under the first, none at or over the second


def _clamp(x, lo, hi):
    return max(lo, min(hi, x))


def winter_score(specs, tyre_cad=None):
    """{"score", "base", "parts": [[name, points, out of, why]], "missing"}. score = the version with the best drive this
    model offers; base = the one without it (None when there is only one). Any missing figure: score None.
    Drive 4 + ground clearance 4 + tyre cost 2 = 10."""
    drive, ground = specs.get("drive") or [], num(specs.get("ground"))
    own = num(tyre_cad)
    tyre = own if own else tyre_set_cad(specs)
    missing = [n for n, ok in (("drive type", bool(drive)), ("ground clearance", ground is not None), ("tyre cost", bool(tyre))) if not ok]
    if missing:
        return {"score": None, "base": None, "parts": [], "missing": missing, "drive": "", "other": ""}
    points = {"AWD": 4.0, "4WD": 4.0, "FWD": 2.5, "RWD": 1.5}
    ranked = sorted([d for d in drive if d in points], key=lambda d: -points[d])
    if not ranked:
        return {"score": None, "base": None, "parts": [], "missing": ["drive type"], "drive": "", "other": ""}
    best, last = ranked[0], ranked[-1]
    clear = 4.0 * _clamp((ground - CLEAR_LO) / (CLEAR_HI - CLEAR_LO), 0, 1)
    tyres = 2.0 * _clamp((TYRE_HI - tyre) / (TYRE_HI - TYRE_LO), 0, 1)
    rest = clear + tyres
    return {"score": round(points[best] + rest, 1), "base": round(points[last] + rest, 1) if points[last] != points[best] else None,
            "drive": best, "other": last if points[last] != points[best] else "", "missing": [], "tyre": tyre, "own": bool(own), "ground": ground,
            "parts": [["Drive", points[best], 4, best], ["Ground clearance", round(clear, 1), 4, "%d mm" % round(ground)],
                      ["Winter tyres", round(tyres, 1), 2, "CA$%d a set, %s" % (round(tyre), "your quote" if own else "our rough estimate")]]}


WINTER_FORMULA = ("Drive: AWD or 4WD 4 points, front-wheel 2.5, rear-wheel 1.5. Ground clearance: 0 points at 120 mm, 4 at 220 mm. "
                  "Winter tyres: 2 points at CA$700 a set, 0 at CA$1,400. Our own simple formula, not a crash or road test.")

# ---------------------------------------------------------------- electric range in winter
RANGE_SOURCES = {
    "recurrent": {"name": "Recurrent, 59,000 cars in the US, 25 November 2026", "url": "https://www.recurrentauto.com/research/winter-ev-range-loss"},
    "caa": {"name": "CAA winter test, Ottawa to Mont-Tremblant, 10 February 2025", "url": "https://www.caa.ca/news/caa-conducts-road-test-of-ev-range-charge-in-winter-conditions/"},
    "naf": {"name": "NAF winter test, Norway, 2 February 2026", "url": "https://www.naf.no/elbil/elprix-nytt/elprix-vinter-2026-rekkeviddetest"},
}
# CAA winter test: official range (NRCan), kilometres driven, percent under the official figure
CAA_TEST = {"Chevrolet Equinox EV": (513, 337, 34), "Ford F-150 Lightning": (515, 296, 35), "Ford Mustang Mach-E": (483, 334, 31),
            "Honda Prologue": (439, 334, 24), "Hyundai Ioniq 5": (410, 262, 36), "Kia EV9": (435, 349, 20), "Polestar 2": (444, 384, 14),
            "Tesla Model 3": (584, 410, 30), "Toyota bZ": (406, 255, 37), "Volkswagen ID.4": (423, 338, 20),
            "Chevrolet Silverado EV": (724, 456, 14), "Volvo EX40": (409, 248, 39)}
CAA_NOTE = {"Toyota bZ": "tested as the bZ4X", "Volvo EX40": "tested as the XC40 Recharge",
            "Chevrolet Silverado EV": "started below a full battery, percentage adjusted by CAA",
            "Ford F-150 Lightning": "started below a full battery, percentage adjusted by CAA"}


def range_basis(specs):
    """Which official test the catalogue's range figure comes from (they don't compare: WLTP reads higher than EPA)."""
    regions = specs.get("regions") or []
    return "EPA" if (not regions or "North America" in regions) else "WLTP"


def winter_range(specs, cold="deep"):
    """{"official", "low", "high" (km), "basis", "loss": [least, most] in percent, "why", "source"} or None when the car isn't
    electric or has no range figure. cold: "freezing" (around 0 °C) or "deep" (-7 to -15 °C)."""
    official = num(specs.get("ev_range"))
    if kind_of(specs) != "ev" or not official:
        return None
    basis = range_basis(specs)
    if basis == "WLTP":
        least, most, src = 18, 38, "naf"
        why = "NAF's two latest winter tests: on average 18% under WLTP in 2025 and 38% in 2026, when it was between -7 and -32 °C."
    elif cold == "freezing":
        least, most, src = 10, 30, "recurrent"
        why = "At 0 °C the best of 43 models kept 90% of its range, the worst 70%, the average 78%."
    else:
        least, most, src = 14, 39, "caa"
        why = "Thirteen electric cars driven until empty at -7 to -15 °C went 14 to 39% less far than their official range."
    return {"official": official, "low": official * (100 - most) / 100.0, "high": official * (100 - least) / 100.0, "basis": basis,
            "loss": [least, most], "why": why, "source": src}


def charging(specs, daily_km, low_keep):
    """Hours to put one winter day's driving back, using the worst winter figure: (kWh, hours on a household socket at 1.4 kW,
    hours on a home charger at 7 kW)."""
    kwh = daily_km * kwh_per_100km(specs) / 100.0 / max(0.3, low_keep)
    return kwh, kwh / 1.4, kwh / 7.0


# ---------------------------------------------------------------- negotiation
OVER_FAIR = 0.03       # paying up to 3% over the fair estimate is still fine


def _down(v, step=100):
    return int(v // step * step)


def negotiate(asking, fair=None, repairs=0, room=5, budget=None, fees=0):
    """Opening offer and walk-away price from numbers the buyer can see. room = percent under the start to open with;
    budget = the most they want to pay in all, fees = tax, registration and other lines on top of the car.
    Returns {"open", "walk", "steps": [[text, amount or None]]}; None without an asking price."""
    asking, fair = num(asking), num(fair)
    if not asking:
        return None
    repairs, fees = max(0, num(repairs) or 0), max(0, num(fees) or 0)
    room = _clamp(num(room) if num(room) is not None else 5, 0, 20)
    start = min(asking, fair) if fair else asking
    steps = [["Asking price", asking]]
    if fair:
        steps.append(["Fair estimate from your comparable ads", fair])
    steps.append(["Start from the lower of the two" if fair else "No fair estimate yet, so start from the asking price", start])
    if repairs:
        steps.append(["Less the repairs you found", -repairs])
    first = start * (100 - room) / 100.0 - repairs
    walk = (min(asking, fair * (1 + OVER_FAIR)) if fair else asking) - repairs
    capped = False
    if budget and budget - fees < walk:
        walk, capped = budget - fees, True
    walk = max(0, _down(walk))
    first = max(0, min(_down(first), walk))
    steps.append(["%g%% under that to open" % room, first])
    steps.append([("Your budget less tax and fees" if capped else ("Fair estimate + 3%, never above the asking price, less repairs" if fair else "The asking price, less repairs")), walk])
    return {"open": first, "walk": walk, "steps": steps, "capped": capped}
