"""The inspection-day checklist: general points, each with the source it comes from. Shared by the page and the server.

Points about ONE model and year are not in here: those come from NHTSA's recalls and complaint counts (Safety.py) and are
always worded as "owners reported", never as "this car has".
"""
SOURCES = {
    "caaq": {"name": "CAA-Quebec, Inspect it yourself (2015)", "url": "https://assets.contentstack.io/v3/assets/blt4cb7085064c0b32f/blt6cc042178f95ae5d/66ad2110f6d0db860c66c09f/Faites_votre_preinspection-EN.pdf"},
    "opc": {"name": "Office de la protection du consommateur, private seller", "url": "https://www.opc.gouv.qc.ca/en/consumer/good-service/vehicle/car-purchase/advice/used-private-vendor"},
    "saaq": {"name": "SAAQ, buying from an individual", "url": "https://saaq.gouv.qc.ca/en/vehicle-registration/registering-vehicle/automobile-motor-home/passenger-vehicle-between-individuals"},
    "tc": {"name": "Transport Canada, using winter tires", "url": "https://tc.canada.ca/en/road-transportation/stay-safe-when-driving/winter-driving/using-winter-tires"},
    "nhtsa": {"name": "NHTSA, tires", "url": "https://www.nhtsa.gov/tires"},
    "nhtsar": {"name": "NHTSA, recalls by VIN", "url": "https://www.nhtsa.gov/recalls"},
}
SEEN = "26 December 2026"

# (key, what to check, what a problem looks like, source)
SECTIONS = [
    ("Papers, before anything else", [
        ("vin", "The VIN on the car, the registration and the ad are the same", "A different or scratched number: stop here.", "caaq"),
        ("owner", "The seller is the owner named on the registration", "Selling for someone else, or won't meet at home.", "opc"),
        ("history", "Ownership history: owners, earlier use, rebuilt or not", "In Québec it comes from the SAAQ (SAAQclic).", "saaq"),
        ("lien", "No debt on the car (RDPRM in Québec)", "A creditor can take the car back, even from you.", "saaq"),
        ("bills", "Repair bills that show the mileage", "The bills and the odometer tell different stories.", "opc"),
        ("recalls", "No open recall for this VIN", "The repair is usually free, but it has to be done.", "nhtsar"),
    ]),
    ("Outside, in daylight", [
        ("panels", "Body panels, doors, hood and trunk line up, same colour", "Uneven gaps or a different shade can mean a repair.", "caaq"),
        ("rust", "No blisters or bulges on fenders, roof edge and doors", "A blister is rust working from under the paint.", "caaq"),
        ("glass", "Windshield, windows, mirrors and light clusters", "Cracks, or water inside a light.", "caaq"),
        ("tread", "Tyre tread is well above the wear bars, and even", "Wear bars level with the tread: the tyre is finished.", "nhtsa"),
        ("winter_tyres", "Winter tyres, if they come with it: over 4 mm and with the snowflake", "Close to 4 mm is too worn for snow.", "tc"),
        ("under", "Look underneath: rocker panels, floor, brake discs", "Holes, flaking rust, fresh drips, a smell of gas.", "caaq"),
    ]),
    ("Under the hood, engine cold", [
        ("oil", "Oil level", "Low or none: maintenance was skipped.", "caaq"),
        ("leaks", "No leaks of oil or antifreeze, no burnt smell", "Wet spots, or a smell of burnt oil.", "caaq"),
    ]),
    ("Inside", [
        ("water", "Carpets, trunk and roof lining are dry", "A musty smell, or rust in the trunk: water gets in.", "caaq"),
        ("belts", "Every seat belt pulls, locks and returns", "Frayed, slow, or stuck.", "caaq"),
        ("lights_on", "Warning lights come on with the key, then go out", "One stays on, or never comes on at all.", "caaq"),
        ("heat", "Heating, air conditioning and all fan speeds", "Not warm on warm, or not cool on cool.", "caaq"),
        ("controls", "Windows, locks, wipers, camera, sound", "Each one is a small bill.", "caaq"),
        ("keys", "Two keys", "CAA-Quebec: a new one can cost up to $500.", "caaq"),
    ]),
    ("On the road", [
        ("start", "Starts cleanly, no smoke, smooth idle", "Blue or white smoke that stays, or a shaking engine.", "caaq"),
        ("brakes", "Brakes straight and quietly", "Vibration, noise, or pulling to one side.", "caaq"),
        ("steer", "Steering wheel is centred when you drive straight", "The car drifts on a flat road.", "caaq"),
        ("gears", "Goes through all gears without slipping or knocking", "Hesitation, thumps, grinding.", "caaq"),
        ("highway", "Quiet at highway speed", "Knocking, humming or vibration that grows with speed.", "caaq"),
        ("after", "Look underneath again after the drive", "New drips where it stood.", "caaq"),
    ]),
]
# What a point is called once it is ticked as a problem: the titles above say how it SHOULD be, so they can't be repeated to a seller
PROBLEMS = {
    "vin": "a VIN that doesn't match everywhere", "owner": "a seller who isn't the registered owner", "history": "a question about the ownership history",
    "lien": "a debt registered on the car", "bills": "no bills that prove the mileage", "recalls": "a recall that is still open",
    "panels": "body panels or paint that don't match", "rust": "rust blisters", "glass": "damaged glass or lights", "tread": "worn or uneven tyres",
    "winter_tyres": "winter tyres too worn for snow, or without the snowflake", "under": "rust, drips or worn discs underneath", "oil": "a low oil level",
    "leaks": "a leak or burnt smell under the hood", "water": "damp inside", "belts": "a seat belt that doesn't work as it should",
    "lights_on": "a warning light that stays on or never lights", "heat": "heating or air conditioning that doesn't work as it should",
    "controls": "something electric inside that doesn't work", "keys": "only one key", "start": "a rough start or smoke", "brakes": "brakes that shake, pull or make noise",
    "steer": "steering that isn't straight", "gears": "gears that slip or knock", "highway": "noise at highway speed", "after": "fresh drips after the drive",
}
TITLES = {k: t for _, items in SECTIONS for k, t, _, _ in items}
STOPPERS = ("vin", "owner", "lien")   # a problem here is about whether to buy at all, not about the price
STATES = ("ok", "bad", "na")


def problem(key, label=""):
    """What a point ticked as a problem is called: on the summary, on the offer sheet and to the seller."""
    if key in PROBLEMS:
        return PROBLEMS[key]
    label = str(label or "something else")
    if label.startswith("Recall: "):
        return "a recall without proof of repair (%s)" % label[8:].lower()
    return "a problem with the " + label.lower()


def points_from(safety):
    """NHTSA's answer for one model and year -> points to look at: [{"key", "title", "detail"}], worded as reports."""
    if not safety or not safety.get("ok"):
        return []
    out = []
    n = (safety.get("complaints") or {}).get("count") or 0
    for name, count in ((safety.get("complaints") or {}).get("top") or [])[:6]:
        if "unknown" in str(name).lower():
            continue   # nothing to look at
        out.append({"key": "c:" + str(name)[:40], "title": name,
                    "detail": "%d of the %d complaints owners filed for this model year mention it. Listen, look and ask." % (count, n)})
    for r in (safety.get("recalls") or [])[:8]:
        out.append({"key": "r:" + str(r.get("id") or r.get("component"))[:40], "title": "Recall: %s" % r.get("component"),
                    "detail": "%s Ask for proof that it was done%s." % (r.get("summary") or "", (" (campaign %s)" % r["id"]) if r.get("id") else "")})
    return out


def summary(ticks):
    """Counts the ticks: {"ok", "bad", "na", "total", "left", "stoppers": [...]}. A count, not a judgement of the car."""
    total = len(TITLES)
    c = {"ok": 0, "bad": 0, "na": 0}
    stop = []
    general = 0
    for k, t in (ticks or {}).items():
        s = t.get("s")
        if s in c:
            c[s] += 1
            general += 1 if k in TITLES else 0
            if s == "bad" and k in STOPPERS:
                stop.append(k)
    return dict(c, total=total, left=max(0, total - general), stoppers=stop)
