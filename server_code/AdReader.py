"""Read a car ad from what a person pastes: the words in the address, and the text they copied. English and French.

The app NEVER opens the address (the marketplaces' terms don't allow robots, and they block them). Every value comes back
with the words it was read from; anything unclear stays empty and turns into a question for the seller.
"""
import re
import unicodedata
from urllib.parse import unquote, urlparse

import anvil.server

from . import Cars, Listings
from . import common as C

THIS_YEAR_PLUS = 2
CUR_BY_HOST = {".ca": "CAD", ".co.uk": "GBP", ".com.au": "AUD", ".de": "EUR", ".fr": "EUR", ".lv": "EUR", ".lt": "EUR", ".ee": "EUR",
               ".it": "EUR", ".es": "EUR", ".nl": "EUR", ".be": "EUR"}
NUM = r"(\d{1,3}(?:[ ,.\u00a0\u202f']\d{3})+|\d{3,7})(?![\d])"


def fold(s):
    """Lower case, no accents, same length per character where possible (so positions still point into the text)."""
    out = []
    for ch in str(s or ""):
        d = unicodedata.normalize("NFKD", ch)
        out.append((d[0] if d else ch).lower() if len(ch.lower()) == 1 else ch)
    return "".join(out)


def _n(s):
    return int(re.sub(r"\D", "", s))


def _words(text, a, b, pad=18):
    """The piece of text a value came from, with a little around it."""
    s = text[max(0, a - pad):b + pad]
    return ("…" if a > pad else "") + re.sub(r"\s+", " ", s).strip() + ("…" if b + pad < len(text) else "")


def match_car(text, cars):
    """[(row, words)] best first: every catalogue model whose make AND model are in the text. The longest name wins, so
    "RAV4 Hybrid" doesn't lose to a shorter model. Two different models of equal length = both are returned (unclear)."""
    t = " " + re.sub(r"[^a-z0-9.]+", " ", fold(text)) + " "
    hits = []
    for r in cars:
        mk = re.sub(r"[^a-z0-9.]+", " ", fold(r["make"])).strip()
        md = re.sub(r"[^a-z0-9.]+", " ", fold(r["model"])).strip()
        short = {"volkswagen": "vw", "chevrolet": "chevy", "mercedes benz": "mercedes"}.get(mk)
        if not (" %s " % mk in t or (short and " %s " % short in t)):
            continue
        for form in {md, md.replace(" ", ""), md.replace("-", " ")}:
            i = t.find(" %s " % form)
            if form and i >= 0:
                hits.append((len(md), i, r, "%s … %s" % (r["make"], form) if " %s %s " % (mk, form) not in t else "%s %s" % (mk, form)))
                break
    hits.sort(key=lambda h: (-h[0], h[1]))
    return [(h[2], h[3]) for h in hits if h[0] == hits[0][0]] if hits else []


SIGNS = [   # words worth a second look -> what to do. Hints to check, never an accusation.
    ("deposit", r"(deposit|depot|acompte)[^.\n]{0,40}(hold|reserve|before|garder|avant)|(hold|reserve)[^.\n]{0,30}(deposit|depot)|send (a |the )?deposit",
     "The ad talks about a deposit to hold the car. Never pay before you have seen it."),
    ("payment", r"gift ?cards?|cartes?[- ]cadeaux?|bitcoin|crypto|western union|moneygram|wire transfer|zelle|virement (bancaire|interac)|e-?transfer",
     "It names a payment that can't be clawed back. Pay at a bank or a registry office, when you sign."),
    ("no_meet", r"(ship|shipping|deliver|livraison)[^.\n]{0,40}(car|vehicle|vehicule|door|domicile)|out of (the )?(country|town)|overseas|deployed|a l'etranger",
     "The seller may not be there in person. If you can't see car and seller together, walk away."),
    ("rush", r"(must|needs? to) (sell|go) (today|now|asap|fast)|first come|won'?t last|vente rapide|premier arrive",
     "It pushes you to hurry. A good deal survives a night's sleep."),
    ("history", r"\b(rebuilt|salvage|branded|flood(ed)?|reconstruit|vga|gravement accidente|perte totale|total loss)\b",
     "It mentions a rebuilt, salvage or flood title. Get the full history and a price that shows it."),
    ("no_inspect", r"\bas[- ]is\b|no inspection|tel quel|sans garantie|no warranty|aux risques",
     "Sold \"as is\": you may give up your rights if a hidden defect turns up. Have it inspected first."),
]


def read(url, text, cars):
    """{"fields": {name: {"value", "words", "from"}}, "models": [...], "signs": [...], "questions": [...]}"""
    f: dict = {}
    signs = []
    slug = ""
    if url:
        p = urlparse(url)
        slug = re.sub(r"[-_+/%=&?.]+", " ", unquote(p.path + " " + p.query)).strip()
    text = str(text or "")
    low = fold(text)
    year_max = C.now().year + THIS_YEAR_PLUS

    def put(k, value, words, frm):
        if k not in f and value is not None:
            f[k] = {"value": value, "words": words, "from": frm}

    # the car: the text first, then the address
    models = match_car(text, cars) or []
    frm = "ad"
    if not models:
        models, frm = match_car(slug, cars), "address"
    if len(models) == 1:
        put("car", models[0][0].get_id(), models[0][1], frm)

    # year: one that stands next to the model or at the start; two different ones = unclear
    def years(s):
        return [(int(m.group(1)), m.start(), m.end()) for m in re.finditer(r"(?<![\d$€£.,])((?:19[89]|20[0-4])\d)(?![\d]|[ ,.]?\d{3}|\s*(?:km|mi|\$|€|£))", s)
                if int(m.group(1)) <= year_max]
    for s, raw, where in ((low, text, "ad"), (slug, slug, "address")):
        ys = years(s)
        if not ys or "year" in f:
            continue
        lab = re.search(r"(?:annee|year|model year)\s*:?\s*((?:19[89]|20[0-4])\d)", s)
        if lab:
            put("year", int(lab.group(1)), _words(raw, lab.start(), lab.end(), 0), where)
        elif len({y[0] for y in ys}) == 1:
            put("year", ys[0][0], _words(raw, ys[0][1], ys[0][2]), where)
        elif models:  # several years: take one only when it stands right before or after the name of the car
            mk = fold(models[0][0]["make"])
            near = [y for y in ys if mk in s[y[2]:y[2] + len(mk) + 3] or mk in s[max(0, y[1] - 40):y[1]]]
            if len({y[0] for y in near}) == 1:
                put("year", near[0][0], _words(raw, near[0][1], near[0][2]), where)

    # price: a number with a money sign; one that is clearly something else (a month, a fee, off) doesn't count
    found = []
    for m in re.finditer(r"(?:(ca\$|c\$|us\$|a\$|\$|€|£|cad|usd|eur|gbp)[ \u00a0]?" + NUM + r"(?!\s?(?:km|kms|mi|miles)\b))|(?:" + NUM + r"[ \u00a0]?(\$|€|£|cad|usd|eur|gbp|dollars))", low):
        v = _n(m.group(2) or m.group(3))
        around = re.split(r"[,;\n]|\. ", low[max(0, m.start() - 26):m.start()])[-1] + " | " + re.split(r"[,;.\n]", low[m.end():m.end() + 16])[0]   # the same phrase only
        if v < 500 or v > 2000000 or re.search(r"/ ?(mo|wk|week|month|sem|mois)|per (month|week)|par (mois|semaine)|a month|biweekly|deposit|depot|fee|frais|save|off\b|rabais|was |repair|worth|valeur|reparation", around):
            continue
        code = re.match(r"[ \u00a0]?(cad|usd|aud|eur|gbp)\b", low[m.end():])   # "$29,500 CAD"
        found.append((v, m, code.group(1) if code else (m.group(1) or m.group(4) or "").strip()))
    lab = re.search(r"(?:asking|price|prix(?: demande)?)\s*:?\s*(?:ca\$|c\$|us\$|a\$|\$|€|£)?\s?" + NUM, low)
    if lab and 500 <= _n(lab.group(1)) <= 2000000:
        put("price", _n(lab.group(1)), _words(text, lab.start(), lab.end(), 0), "ad")
    elif len({x[0] for x in found}) == 1:
        put("price", found[0][0], _words(text, found[0][1].start(), found[0][1].end()), "ad")
    prices = sorted({x[0] for x in found})
    sign = next((x[2] for x in found), "")
    cur = {"ca$": "CAD", "c$": "CAD", "cad": "CAD", "us$": "USD", "usd": "USD", "a$": "AUD", "aud": "AUD", "€": "EUR", "eur": "EUR", "£": "GBP", "gbp": "GBP"}.get(sign)
    h = Listings.host(url) if url else ""
    if cur:
        put("currency", cur, sign.upper(), "ad")
    else:
        for end, c in CUR_BY_HOST.items():
            if h.endswith(end):
                put("currency", c, "the address ends in " + end, "address")

    # distance: labelled, or a number with km / miles; "100 km" trips and battery range don't count
    for m in re.finditer(r"(?:(?:odometer|mileage|kilometrage|odometre|km)\s*:?\s*" + NUM + r")|(?:" + NUM + r"\s?(km|kms|kilometers|kilometres|miles|mi|k km)\b)|(?<![\d$])(\d{2,3})\s?k\s?(km|kms|miles|mi)\b", low):
        after = low[m.start():m.end() + 24]
        if re.search(r"range|autonomie|per |/100|par charge|warranty|garantie", after + low[max(0, m.start() - 22):m.start()]):
            continue
        raw = m.group(1) or m.group(2)
        v = _n(raw) if raw else int(m.group(4)) * 1000
        unit = (m.group(3) or m.group(5) or ("miles" if "mile" in after and "mileage" not in after else "km"))
        if v < 50 or v > 900000:
            continue
        km = int(round(v * 1.609344)) if unit.startswith("mi") else v
        put("km", km, _words(text, m.start(), m.end(), 6), "ad")
        break

    private = re.search(r"\b(private (sale|seller)|by owner|proprietaire|particulier|one owner selling)\b", low)
    dealer = re.search(r"\b(dealer(ship)?|concessionnaire|financing available|financement|omvic|amvic)\b", low)
    who = private or dealer
    if who:
        put("seller", "Private seller" if private else "Dealer", _words(text, who.start(), who.end()), "ad")

    for key, rx, say in SIGNS:
        m = re.search(rx, low)
        if m:
            before = low[max(0, m.start() - 14):m.start()]
            if key == "history" and re.search(r"\b(no|not|never|non|pas|jamais|aucun)\b", before):
                continue
            signs.append({"key": key, "words": _words(text, m.start(), m.end(), 24), "say": say})
    return {"fields": f, "models": [{"id": r.get_id(), "name": "%s %s" % (r["make"], r["model"])} for r, _ in models[:6]],
            "prices": prices[:6], "signs": signs, "questions": questions(f, low, bool(text.strip())), "read_text": bool(text.strip())}


def questions(f, low, have_text):
    """What to ask the seller: whatever the ad leaves open, most useful first."""
    q = []

    def silent(rx):
        return not re.search(rx, low)
    if "price" not in f:
        q.append("What is your price, and what does it include?")
    if "km" not in f:
        q.append("What does the odometer read today? A photo of it is fine.")
    if "year" not in f:
        q.append("Which model year is it, and which trim?")
    if silent(r"accident|collision|carfax|carproof|history report|rapport d'historique"):
        q.append("Has it ever been in an accident or an insurance claim? May I see the history report?")
    if silent(r"\b(first|one|1|single|second|two|2)[- ]owner|proprietaire|owners"):
        q.append("How many owners has it had, and is the registration in your name?")
    if silent(r"\bvin\b|\bniv\b"):
        q.append("Can you send me the VIN, so I can check for recalls and debts?")
    if silent(r"maintenance|service record|service history|entretien|factures|serviced"):
        q.append("Do you have the service bills?")
    if silent(r"winter ti|snow ti|pneus d'hiver|pneus hiver|4 pneus"):
        q.append("Do winter tyres come with it, and how old are they?")
    q.append("May I have my own mechanic look at it before we agree?")
    q.append("Why are you selling it?" if (f.get("seller") or {}).get("value") != "Dealer" else "What is the total out the door, with every fee, in writing?")
    if not have_text:
        q = q[:4] + q[-2:]
    return q[:8]


@anvil.server.callable
def read_ad(url, text):
    """Free, no account needed, nothing is stored. The address is read as words; it is never opened."""
    Cars.ready()
    url = C.text(url, 1000)
    text = C.text(text, 12000, multiline=True)
    if url and (not url.lower().startswith(("http://", "https://")) or not Listings.host(url)):
        return C.fail("Paste the full address of the ad (it starts with https://).")
    if not url and len(text) < 12:
        return C.fail("Paste the ad's address, its text, or both.")
    if C.rate_limited("read_ad", 80, 3600):
        return C.fail("That's a lot of ads in one hour. Try again a little later.")
    r = read(url, text, Cars.published())
    r["host"] = Listings.host(url) if url else ""
    c = (r["fields"].get("car") or {}).get("value")
    if c:
        r["car"] = Cars.summary(C.row_by_id(Cars.app_tables.cars, c))
    return C.ok(**r)
