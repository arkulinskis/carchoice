"""Two people rate the same five cars apart, then see where they agree. The second person comes by link, without an account.

Neither side can see the other's answers, or even how many were given, until BOTH have finished. The owner can end the
link at any time; it then shows nothing. The link alone never gives back what the second person typed: that needs the key their
own browser made (kept as a hash in b_ratings["_k"]), so the owner can't peek by opening the link signed out. Names are typed by the people themselves, never made from an email address.
"""
import hashlib
import json
import secrets

import anvil.server
import anvil.tables as tables
from anvil.tables import app_tables

from . import Cars, Lifetime, Shortlist
from . import common as C

WISHES = ["looks", "space", "price", "drive"]   # what someone likes about a car (optional ticks)


def _t():
    return getattr(app_tables, "couples", None)


def _by_token(token):
    t = _t()
    if t is None or not isinstance(token, str) or not 10 <= len(token) <= 60:
        return None
    return t.get(token=token)


def _cars(row):
    out = []
    for i in (row["cars"] or {}).get("ids") or []:
        car = C.row_by_id(app_tables.cars, i)
        if car is not None:
            out.append(Cars.summary(car))
    return out


def _side(row, me):
    return "a" if me is not None and row["user"] == me else "b"


def _hash(key):
    return hashlib.sha256(key.encode()).hexdigest() if isinstance(key, str) and 10 <= len(key) <= 80 else ""


def _same_device(row, key):
    """Is this the browser the second person started in? Nobody started yet: yes."""
    k = (row["b_ratings"] or {}).get("_k")
    return not k or secrets.compare_digest(k, _hash(key))


def _results(row, cars):
    a, b = row["a_ratings"] or {}, row["b_ratings"] or {}
    out: list = []
    for c in cars:
        x, y = a.get(c["id"]) or {}, b.get(c["id"]) or {}
        sa, sb = x.get("stars") or 0, y.get("stars") or 0
        no = bool(x.get("no")) or bool(y.get("no"))
        row_out: dict = {"id": c["id"], "name": c["name"], "a": sa, "b": sb, "a_no": bool(x.get("no")), "b_no": bool(y.get("no")), "no": no,
                    "a_note": x.get("note") or "", "b_note": y.get("note") or "", "gap": abs(sa - sb), "sum": sa + sb, "low": min(sa, sb),
                    "both": [w for w in WISHES if w in (x.get("likes") or []) and w in (y.get("likes") or [])]}
        out.append(row_out)
    # the one nobody rules out and the less keen person likes most
    out.sort(key=lambda r: (r["no"], -r["low"], -r["sum"]))
    return out


def _view(row, me, key=None):
    side, cars = _side(row, me), _cars(row)
    done = bool(row["a_done"] and row["b_done"])
    mine = {k: v for k, v in (row[side + "_ratings"] or {}).items() if k != "_k"}
    if side == "b" and not _same_device(row, key):
        mine = {}
    return {"side": side, "cars": cars, "a_name": row["a_name"] or "Your partner", "b_name": row["b_name"] or "Your partner", "wishes": WISHES,
            "my_done": bool(row[side + "_done"]), "other_done": bool(row[("b" if side == "a" else "a") + "_done"]), "both": done,
            "mine": mine, "results": _results(row, cars) if done else None,
            "token": row["token"], "owner": side == "a"}


@anvil.server.callable(require_user=True)
@tables.in_transaction
def couple_start(name=""):
    """A new round about the member's five. The first is free; more need the buying kit."""
    me = C.require_user()
    t = _t()
    if t is None:
        return C.fail("Rating together isn't ready yet: the app's database needs a quick update first.")
    ids = [p["car"].get_id() for p in Shortlist._rows(me) if p["car"] is not None]
    if len(ids) < 2:
        return C.fail("Put at least two cars in your five first.")
    old = list(t.search(user=me))
    if old and not Lifetime.unlocked(me):
        return dict(C.fail("Your first round is free. The buying kit opens as many as you like."), locked=True)
    for r in old:
        if not r["ended"]:
            r.update(ended=True, updated=C.now())
    row = t.add_row(token=secrets.token_urlsafe(18), user=me, cars={"ids": ids}, a_name=C.text(name, 40) or C.public_name(me),
                    b_name="", a_ratings={}, b_ratings={}, a_done=False, b_done=False, ended=False, created=C.now(), updated=C.now())
    return C.ok(token=row["token"])


@anvil.server.callable(require_user=True)
def couple_mine():
    me = C.require_user()
    t = _t()
    rows = [] if t is None else sorted(t.search(user=me), key=lambda r: C.iso(r["created"]) or "", reverse=True)
    return C.ok(rounds=[{"token": r["token"], "cars": [c["name"] for c in _cars(r)], "ended": bool(r["ended"]), "both": bool(r["a_done"] and r["b_done"]),
                         "a_done": bool(r["a_done"]), "b_done": bool(r["b_done"]), "created": C.iso(r["created"])} for r in rows[:20]])


@anvil.server.callable
def couple_get(token, key=None):
    row = _by_token(token)
    if row is None or row["ended"]:
        return C.fail("This link has ended or was never there. Ask for a new one.")
    return C.ok(**_view(row, C.me(), key))


@anvil.server.callable
@tables.in_transaction
def couple_rate(token, ratings, name="", finish=False, key=None):
    """Save one side's answers. finish=True closes that side: after that nothing can be changed, so nobody rates twice."""
    row = _by_token(token)
    if row is None or row["ended"]:
        return C.fail("This link has ended or was never there. Ask for a new one.")
    me = C.me()
    side = _side(row, me)
    if row[side + "_done"]:
        return C.fail("These answers are finished. They can't be changed any more.")
    if side == "b" and not _same_device(row, key):
        return C.fail("Someone is already answering with this link in another browser. Carry on there, or ask for a new link.")
    if not isinstance(ratings, dict) or len(json.dumps(ratings)) > 12000:
        return C.fail("Those answers didn't make sense.")
    ids = (row["cars"] or {}).get("ids") or []
    clean: dict = {}
    for i in ids:
        x = ratings.get(i)
        if isinstance(x, dict):
            s = x.get("stars")
            clean[i] = {"stars": int(s) if isinstance(s, (int, float)) and 1 <= s <= 5 else 0, "no": bool(x.get("no")),
                        "likes": [w for w in WISHES if w in (x.get("likes") or [])], "note": C.text(x.get("note"), 200)}
    if side == "b" and _hash(key):
        clean["_k"] = _hash(key)
    here = [c["id"] for c in _cars(row)]
    if finish and any(not clean.get(i, {}).get("stars") for i in here):
        return C.fail("Give every car some stars first, also the ones you don't like.")
    vals: dict = {side + "_ratings": clean, "updated": C.now()}
    if C.text(name, 40):
        vals[side + "_name"] = C.text(name, 40)
    if finish:
        vals[side + "_done"] = True
    row.update(**vals)
    return C.ok(**_view(row, me, key))


@anvil.server.callable(require_user=True)
def couple_end(token):
    """The owner ends the link; both people's answers are deleted."""
    me = C.require_user()
    row = _by_token(token)
    if row is not None and row["user"] == me:
        row.update(ended=True, a_ratings={}, b_ratings={}, b_name="", updated=C.now())
    return C.ok()
