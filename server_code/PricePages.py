"""Public pages "Is this a good price?": /good-price (the list) and /good-price/<model>-<year>, plain HTML for search engines
and shared links.

A SHORT list on purpose: eight models, two years each, only years of the generation that is in our table (so size, fuel use
and price new belong to the same car). Every figure on a page is one the app really has: today's price new, our stated ageing rule with
its spread, our cost view, NHTSA's records for that model year, and an anonymous total of members' ads once there are
enough. No invented market prices: with too few ads the page says so.
"""
import html
from typing import Any, cast

import anvil.server
from anvil.tables import app_tables

from . import Cars, Lifetime, Listings, Safety
from . import carmath, lifetime_config
from . import common as C
from . import seo_routes as SEO

MODELS = [("toyota-corolla", (2021, 2023)), ("honda-civic", (2022, 2024)), ("honda-cr-v", (2023, 2024)), ("nissan-rogue", (2021, 2023)),
          ("hyundai-tucson", (2022, 2024)), ("mazda-mazda3", (2021, 2023)), ("ford-f-150", (2021, 2023)), ("hyundai-ioniq-5", (2022, 2024))]
PAGES = [("/good-price/%s-%d" % (slug, y), slug, y) for slug, ys in MODELS for y in ys]
ASSUME = {"years": 5, "new": False, "distance": 12000, "fuel": 3.4, "power": 0.17, "insurance": 1800, "down": 100, "rate": 0, "term": 0,
          "units": "imperial", "fx": 1}
e = html.escape

# the sitemap and the "Pages" list of llms.txt are built from these two lists (seo_routes.py itself is generated: not edited)
FACTS = cast(Any, SEO.SEO)
FACTS.setdefault("sitemap_extra", []).extend(["/good-price"] + [p for p, _, _ in PAGES])
FACTS.setdefault("pages", []).append(["Is this a good price? Eight used models checked", "/good-price"])


def usd(v):
    return "$" + format(int(round(v, -2)), ",")


def _car(slug):
    r = app_tables.cars.get(slug=slug)
    return r if r is not None and (r["status"] or "published") == "published" else None


def _nhtsa(row, year):
    """The cached answer, else one quiet look-up. None when NHTSA doesn't answer (never cached as "nothing found")."""
    make, model = str(row["make"]), str(row["model"])
    key = "%s|%s|%d" % (Safety._norm(make), Safety._norm(model), year)
    d = Safety._cached(key)
    if d is None:
        try:
            d = Safety.fetch(make, model, year)
        except Exception as err:
            print("price page: NHTSA didn't answer for %s: %r" % (key, err))
            return None
        Safety._store(key, d)
    return d


STYLE = """<style>.tbl{overflow-x:auto;margin:14px 0}table{border-collapse:collapse;width:100%;font-size:16px;font-variant-numeric:tabular-nums}
th,td{text-align:left;vertical-align:top;padding:8px 10px;border-bottom:1px solid var(--line)}thead th{font-size:14px;color:var(--muted)}
.range{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;margin:6px 0 2px}.range b{font-size:clamp(30px,7vw,46px);line-height:1.1;letter-spacing:-.02em}
.bar{position:relative;height:14px;background:var(--line);border-radius:3px;margin:18px 0 6px}.bar i{position:absolute;top:0;bottom:0;background:var(--brand);border-radius:3px}
.ends{display:flex;justify-content:space-between;color:var(--muted);font-size:14px}.note{color:var(--muted);font-size:15px}
nav.crumbs{font-size:15px;margin-bottom:10px}.offer{border-top:3px solid #d9541e;padding-top:14px;margin-top:34px}@media (prefers-color-scheme: dark){.bar i{background:#78b0dc}}</style>"""


def _page(o, path, title, desc, h1, lead, body):
    s = SEO.SEO
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(t)s | CarChoice</title><meta name="description" content="%(d)s"><link rel="canonical" href="%(o)s%(p)s">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
<meta property="og:type" content="article"><meta property="og:site_name" content="CarChoice"><meta property="og:title" content="%(t)s">
<meta property="og:description" content="%(d)s"><meta property="og:url" content="%(o)s%(p)s"><meta property="og:image" content="%(o)s/_/theme/og-image.png">
<meta name="twitter:card" content="summary_large_image"><link rel="icon" href="%(o)s/_/theme/%(icon)s">
%(style)s%(own)s</head><body>
<header><div class="wrap"><div class="brand"><img src="%(o)s/_/theme/%(icon)s" alt="" width="52" height="52">CarChoice</div>
<h1>%(h1)s</h1><p class="lead">%(lead)s</p><a class="cta" href="%(o)s/#paste">Check an ad you found</a></div></header>
<main><div class="wrap">%(body)s</div></main>
<footer><div class="wrap">CarChoice is made by <a href="https://arkvital.com">Arkvital</a> in Montreal, Canada. It sells no cars and takes no commission.
<a href="%(o)s/about">About</a> &middot; <a href="%(o)s/good-price">All checked models</a></div></footer></body></html>""" % {
        "t": e(title), "d": e(desc), "o": e(o), "p": e(path), "icon": e(str(s.get("icon", "icon-512.png"))), "style": SEO._style(), "own": STYLE,
        "h1": e(h1), "lead": e(lead), "body": body}


def _offer(o):
    if Lifetime.gate_on():
        price = "The buying kit costs $%s once, not per car and not per month. Your first sheet is free." % lifetime_config.PRICE
    else:
        price = "There is no charge for it at the moment."
    return ("<section class=\"offer\"><h2>Take numbers to the seller</h2><p>Save the ads you find and CarChoice compares them with each other, shows every step, "
            "and writes a one-page negotiation sheet: an opening offer, the reasons from the ads, and the price to walk away at. %s "
            "The comparison, the recalls and the inspection checklist are free for everyone.</p><p><a class=\"cta\" href=\"%s/#auth/signup\">Start with your ads</a></p></section>" % (e(price), e(o)))


def model_page(o, slug, year):
    row = _car(slug)
    if row is None:
        return None
    s, name = row["specs"] or {}, "%s %s" % (row["make"], row["model"])
    age = max(0, C.now().year - year)
    val = carmath.aged_value(carmath.num(s.get("price")), age)
    full = "%d %s" % (year, name)
    b = ["<nav class=\"crumbs\"><a href=\"%s/good-price\">Checked models</a> &rsaquo; %s</nav>" % (e(o), e(full))]
    if val:
        lo, mid, hi = val
        new = float(s["price"])
        b.append("<h2>What our ageing rule gives</h2><div class=\"range\"><b>%s to %s</b><span>middle %s, US dollars</span></div>" % (usd(lo), usd(hi), usd(mid)))
        b.append("<div class=\"bar\" aria-hidden=\"true\"><i style=\"left:%.1f%%;width:%.1f%%\"></i></div><div class=\"ends\"><span>$0</span><span>%s, today's price new</span></div>"
                 % (100 * lo / new, max(1.5, 100 * (hi - lo) / new), usd(new)))
        b.append("<p>This is arithmetic, not a market price: today's starting price new (%s, approximate, basic trim), less 20%% in the first year and 12%% in every year after, "
                 "%d years in all. The range is the same rule at 15 to 25%% for the first year and 9 to 15%% after. A higher trim, low or high mileage, accidents and your region move the real price outside it.</p>" % (usd(new), age))
    seen = [(cur, Listings.everyone(row, cur, year)) for cur in ("USD", "CAD")]
    good = [(c, x) for c, x in seen if x["enough"]]
    b.append("<h2>What members' ads say</h2>")
    if good:
        for c, x in good:
            b.append("<p><strong>%s %s</strong> is the middle asking price of %d ads members saved, put on the %d model year and %s km. "
                     "Asking prices, not sale prices.</p>" % (e(c), format(x["middle"], ","), x["ads"], year, format(x["km"], ",")))
    else:
        b.append("<p><strong>Not enough data.</strong> We show an anonymous middle price from %d ads saved by at least %d members, and this model isn't there yet. "
                 "What works today: save three ads you found yourself and CarChoice puts them on the same year and distance.</p>" % (Listings.MIN_EVERYONE, Listings.MIN_PEOPLE))
    d = _nhtsa(row, year)
    b.append("<h2>Recalls and complaints on record</h2>")
    if d is None:
        b.append("<p>NHTSA, the US road-safety regulator, didn't answer just now. <a href=\"https://www.nhtsa.gov/recalls\">Look the car up on nhtsa.gov</a>.</p>")
    else:
        c = d["complaints"]
        if c.get("unknown"):
            b.append("<p>For the %s, <a href=\"%s\">NHTSA's public record</a> has %d recall%s. It files this model's complaints under other names, so we can't count them: look there.</p>"
                     % (e(full), e(d["url"]), d["recall_count"], "" if d["recall_count"] == 1 else "s"))
        else:
            b.append("<p>For the %s, <a href=\"%s\">NHTSA's public record</a> has %d recall%s and %s complaint%s filed by owners in the US. Popular cars collect more complaints simply because there are more of them.</p>"
                     % (e(full), e(d["url"]), d["recall_count"], "" if d["recall_count"] == 1 else "s", format(c["count"], ","), "" if c["count"] == 1 else "s"))
        if c["top"]:
            b.append("<div class=\"tbl\"><table><thead><tr><th scope=\"col\">What owners reported</th><th scope=\"col\">Complaints that mention it</th></tr></thead><tbody>%s</tbody></table></div>"
                     % "".join("<tr><th scope=\"row\">%s</th><td>%d</td></tr>" % (e(str(k)), n) for k, n in c["top"]))
        if d["recalls"]:
            b.append("<p>Recalls to ask about, with proof of the repair:</p><ul>%s</ul>" % "".join(
                "<li><strong>%s</strong> (%s, campaign %s): %s</li>" % (e(r["component"]), e(r["date"][:4]), e(r["id"]), e(r["summary"])) for r in d["recalls"][:5]))
    est = carmath.estimate(s, ASSUME, val[1]) if val else None
    if est:
        line = lambda k, t: "<tr><th scope=\"row\">%s</th><td>%s</td></tr>" % (t, usd(est[k])) if est[k] else ""  # noqa: E731
        b.append("<h2>Five more years with it</h2><p>Bought at the middle figure above: about <strong>%s to %s</strong> in all after selling it again.</p>" % (usd(est["low"]), usd(est["high"])))
        b.append("<div class=\"tbl\"><table><tbody>%s</tbody></table></div><p class=\"note\">12,000 miles a year, gas at $3.40 a gallon, power at $0.17 a kWh, insurance at $1,800 a year, paid cash. Put in your own numbers in the app.</p>"
                 % (line("lost", "Value lost") + line("energy", "Fuel or charging") + line("insurance", "Insurance") + line("maintenance", "Maintenance") + line("tyres", "Tires")))
    w = carmath.winter_score(s)
    if w["score"] is not None:
        b.append("<h2>In winter</h2><p>Our winter score: <strong>%s of 10</strong>%s. %s</p><p class=\"note\">%s <a href=\"%s\">SAAQ</a></p>" % (
            w["score"], (" with %s, %s with %s" % (w["drive"], w["base"], {"FWD": "front-wheel drive", "RWD": "rear-wheel drive"}.get(w["other"], w["other"]))) if w["other"] else "",
            e(carmath.WINTER_FORMULA), e(carmath.WINTER_LAW["line"]), e(carmath.WINTER_LAW["url"])))
    b.append("<p><a href=\"%s/#inspect/car/%s/%d\">Open the inspection-day checklist for this model and year</a> (free, no account).</p>" % (e(o), e(anvil_id(row)), year))
    b.append(_offer(o))
    others = [(p, sl, y) for p, sl, y in PAGES if (sl == slug) != (y == year)][:4]
    b.append("<h2>More checked models</h2><ul>%s</ul>" % "".join("<li><a href=\"%s%s\">%s</a></li>" % (e(o), e(p), e("%d %s" % (y, _name(sl)))) for p, sl, y in others))
    desc = "%s: what an honest ageing rule gives, the recalls and complaints on record at NHTSA, and what five more years cost. No invented market prices." % full
    return _page(o, "/good-price/%s-%d" % (slug, year), "Is this a good price for a %s?" % full, desc, "Is this a good price for a %s?" % full,
                 "What can be worked out honestly, and what can't.", "".join(b))


def anvil_id(row):
    from urllib.parse import quote
    return quote(row.get_id(), safe="")


def _name(slug):
    r = _car(slug)
    return "%s %s" % (r["make"], r["model"]) if r is not None else slug.replace("-", " ").title()


def index_page(o):
    rows = []
    for slug, years in MODELS:
        r = _car(slug)
        if r is None:
            continue
        p = carmath.num((r["specs"] or {}).get("price"))
        links = " &middot; ".join("<a href=\"%s/good-price/%s-%d\">%d</a>" % (e(o), slug, y, y) for y in years)
        rows.append("<tr><th scope=\"row\">%s</th><td>%s</td><td>%s</td></tr>" % (e("%s %s" % (r["make"], r["model"])), usd(p) if p else "", links))
    body = ("<h2>Eight models, two years each</h2><div class=\"tbl\"><table><thead><tr><th scope=\"col\">Model</th><th scope=\"col\">New today, from</th><th scope=\"col\">Year</th></tr></thead><tbody>%s</tbody></table></div>"
            "<p>A short list on purpose. Each page is one car and one model year of the generation in our table. Any other car: paste the ad in the app, or open its page on <a href=\"%s/#explore\">Explore</a>.</p>"
            "<h2>How we judge a price</h2><p>We don't have a secret market price, so we don't show one. There is an ageing rule you can check with a calculator, the public recall record, and the ads people save. "
            "A middle price from ads only appears with %d of them from at least %d members.</p>%s" % ("".join(rows), e(o), Listings.MIN_EVERYONE, Listings.MIN_PEOPLE, _offer(o)))
    return _page(o, "/good-price", "Is this a good price? Eight used models checked", "What an honest ageing rule, NHTSA's records and real ads say about eight popular used cars, two model years each.",
                 "Is this a good price?", "Eight popular used cars, with only the numbers we can show you.", body)


def _html(text, status=200):
    import anvil
    return anvil.server.HttpResponse(status, anvil.BlobMedia("text/html; charset=utf-8", text.encode("utf-8")), headers={"Cache-Control": "public, max-age=3600"})


if SEO.ROUTE:
    @SEO.ROUTE("/good-price")
    def good_price_index(**params):
        Cars.ready()
        return _html(index_page(SEO.origin()))

    def _route(i, path, slug, year):
        def good_price(**params):
            Cars.ready()
            t = model_page(SEO.origin(), slug, year)
            return _html(t) if t else _html(index_page(SEO.origin()), 404)
        good_price.__name__ = "good_price_%d" % i
        return cast(Any, SEO.ROUTE)(path)(good_price)

    for _i, (_p, _s, _y) in enumerate(PAGES):
        _route(_i, _p, _s, _y)
