import json

import anvil.js
import anvil.server
from anvil import *
from anvil.js import window

from ._anvil_designer import InspectTemplate
from ... import checklist, fmt, router, state

STORE = "inspect."     # carchoice.inspect.<key>: everything the page needs, so it opens without a connection
INDEX = "inspect_index"


def _load(name, empty):
    try:
        v = json.loads(state.store_get(name) or "null")
    except Exception:
        v = None
    return v if isinstance(v, type(empty)) else empty


class Inspect(InspectTemplate):
    """#inspect: your inspections. #inspect/listing/<id> or #inspect/car/<id>/<year>: the checklist for one car.

    Works at the kerb without a signal: opening it once keeps the car, NHTSA's points and every tick in this browser, and a copy of
    the app itself (CC.offline). Ticks go to the account when there is one and a connection; per point the newest answer wins.
    Photos never leave the device (CC.photos)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.args = [str(a) for a in args]
        self.d: dict = {}
        self._timer = 0
        self._online = anvil.js.report_exceptions(self._back_online)
        self._net = anvil.js.report_exceptions(self._draw_net)
        self._sync_js = anvil.js.report_exceptions(self._sync)
        state.heading(self.title, 1)
        state.live(self.net)
        self.groups_panel.add_event_handler("x-tick", self._tick)
        self.groups_panel.add_event_handler("x-photo", self._photo)
        self.list_panel.add_event_handler("x-delete", self._delete)
        one = len(self.args) >= 2 and self.args[0] in ("listing", "car")
        self.one_box.visible, self.list_box.visible = one, not one
        if one:
            self._open()
        else:
            self._list()

    # ------------------------------------------------------------------ the list
    def _list(self):
        self.title.text = "Inspection day"
        self.lead.text = "A checklist for seeing a car in person. Open it once at home and it works without a signal at the kerb. You can print it too."
        rows, seen = [], set()
        for key, x in _load(INDEX, {}).items():
            d = _load(STORE + key, {})
            if d:
                seen.add(key)
                rows.append({"key": key, "name": d.get("name") or "A car", "when": "on this device", "sum": checklist.summary(d.get("ticks") or {}), "args": x, "id": None})
        if state.me() and not state.offline():
            for i in anvil.server.call("list_inspections")["inspections"]:
                old = next((r for r in rows if r["key"] == i["key"]), None)
                if old:
                    old["id"], old["when"] = i["id"], state.short_date(i["updated"])
                    continue
                kind, rest = i["key"].split(":", 1)
                rows.append({"key": i["key"], "name": i["name"], "when": state.short_date(i["updated"]), "sum": i["summary"], "id": i["id"],
                             "args": ["listing", rest] if kind == "l" else ["car"] + rest.rsplit(":", 1)})
        self.list_panel.items = rows
        self.no_list.visible = not rows

    def _delete(self, item, **event_args):
        if not confirm("The ticks, notes and photos of this inspection are deleted.", title="Delete it?", buttons=[("Cancel", False), ("Delete", True)], role="app-dialog"):
            return
        if item["id"] and state.call("delete_inspection", item["id"]) is None:
            return
        idx = _load(INDEX, {})
        idx.pop(item["key"], None)
        state.store_set(INDEX, json.dumps(idx))
        state.store_set(STORE + item["key"], "")
        window.CC.photos.clear(item["key"], lambda ok: None)
        self._list()

    # ------------------------------------------------------------------ one car
    def _open(self):
        kept = next((_load(STORE + k, {}) for k, a in _load(INDEX, {}).items() if list(a)[:len(self.args)] == self.args), {})
        r = None
        if not state.offline():
            try:
                r = anvil.server.call("inspection_for", *(self.args + [None])[:3])
            except anvil.server.AppOfflineError:
                r = None
        if r and not r.get("ok"):
            self.one_box.visible = False
            self.title.text, self.lead.text = "That checklist can't open", r.get("error") or ""
            return
        if r:
            ticks = dict(((r.get("saved") or {}).get("ticks")) or {})
            for k, t in (kept.get("ticks") or {}).items():   # what was ticked here and not sent yet
                if k not in ticks or (t.get("t") or 0) >= (ticks[k].get("t") or 0):
                    ticks[k] = t
            saved = r.get("saved") or {}
            newest = kept if (kept.get("note_t") or 0) >= (saved.get("note_t") or 0) and kept.get("note") is not None else saved
            self.d = {"key": r["key"], "name": r["name"], "year": r["year"], "nhtsa": r["nhtsa"] if r["nhtsa"]["state"] != "down" or not kept else kept["nhtsa"],
                      "ticks": ticks, "currency": r.get("currency") or "USD", "note": newest.get("note") or "", "note_t": newest.get("note_t") or 0, "sent": kept.get("sent", True)}
            idx = _load(INDEX, {})
            idx[r["key"]] = self.args
            state.store_set(INDEX, json.dumps(idx))
            self._keep()
        elif kept:
            self.d = kept
        else:
            self.one_box.visible = False
            self.title.text, self.lead.text = "No connection", "This checklist hasn't been opened on this device yet, so there is no copy to show. Open it once with a connection."
            return
        self.photos: dict = {}
        self._draw()
        window.CC.photos.list(self.d["key"], anvil.js.report_exceptions(self._got_photos))

    def _keep(self):
        state.store_set(STORE + self.d["key"], json.dumps(self.d))

    def _point(self, key, title, detail, src=None):
        t = self.d["ticks"].setdefault(key, {"s": "", "n": "", "c": None, "t": 0})
        if key not in checklist.TITLES:
            t["l"] = title[:80]
        s = checklist.SOURCES.get(src or "")
        return {"key": key, "title": title, "detail": detail, "src": s["name"] if s else "", "url": s["url"] if s else "", "tick": t, "photos": []}

    def _draw(self):
        d, n = self.d, self.d["nhtsa"]
        self.title.text = d["name"]
        self.lead.text = "Tap what you see. Every tick is kept on this device at once."
        groups = [{"title": title, "points": [self._point(k, t, p, s) for k, t, p, s in items]} for title, items in checklist.SECTIONS]
        pts = n.get("points") or []
        if pts:
            groups.insert(0, {"title": "What owners of this model year reported", "points": [self._point(p["key"], p["title"], p["detail"]) for p in pts]})
        self.groups_panel.items = groups
        self.nhtsa_text.text = {
            "ok": "%s and %s on record with NHTSA, the US road-safety regulator, for the %s %s. They say what to look at, not what this car has." % (
                "An unknown number of complaints" if n.get("complaints") is None else state.plural(n["complaints"], "complaint"), state.plural(n.get("recalls") or 0, "recall"), n.get("year"), n.get("name")),
            "empty": "NHTSA has no recalls or complaints on record for this model year.",
            "down": "NHTSA didn't answer just now, so its points are missing. Open this page again later for them.",
            "none": "No model year is known, so NHTSA's recalls and complaints aren't in the list."}[n["state"]]
        self.nhtsa_link.visible = bool(n.get("url"))
        if n.get("url"):
            state.set_attr(self.nhtsa_link, "href", n["url"])
        self.note_box.text = d.get("note") or ""
        self.sources.text = "General points from CAA-Quebec, the Office de la protection du consommateur, the SAAQ, Transport Canada and NHTSA, read on %s." % checklist.SEEN
        listing = d["key"].startswith("l:")
        self.offer_link.visible = listing
        if listing:
            state.set_attr(self.offer_link, "href", router.href("sheet", d["key"][2:]))
        self.no_account.visible = not state.me()
        self._sum()
        self._draw_net()

    def _sum(self):
        d = self.d
        s = checklist.summary(d["ticks"])
        done = s["total"] - s["left"]
        self.progress.text = "%d of %d checked" % (done, s["total"])
        self.dom_nodes["bar"].style.width = "%d%%" % round(100.0 * done / s["total"])
        self.sum_line.text = "%d fine, %s, %d you couldn't tell, %d still open." % (s["ok"], state.plural(s["bad"], "problem"), s["na"], s["left"])
        self.stop_box.visible = bool(s["stoppers"])
        self.stop_box.text = "Stop and settle this first: %s." % "; ".join(checklist.problem(k) for k in s["stoppers"])
        bad = [(checklist.problem(k, t.get("l")), t) for k, t in d["ticks"].items() if t.get("s") == "bad"]
        cost = sum(t.get("c") or 0 for _, t in bad)
        self.bad_panel.items = [{"left": name[:1].upper() + name[1:] + ((": " + t["n"]) if t.get("n") else ""), "right": fmt.money(t["c"], d["currency"]) if t.get("c") else ""} for name, t in bad] + (
            [{"left": "Your estimates together", "right": fmt.money(cost, d["currency"]), "strong": True}] if cost else [])

    def _tick(self, key, typing=False, **event_args):
        self.d["ticks"][key]["t"] = float(window.Date.now())
        self.d["sent"] = False
        self._keep()
        if not typing:
            self._sum()
        self._soon()

    @handle("note_box", "change")
    def note_box_change(self, **event_args):
        """Kept while typing: a phone that is locked or closed mid-sentence loses nothing."""
        self.d["note"], self.d["note_t"], self.d["sent"] = self.note_box.text or "", float(window.Date.now()), False
        self._keep()
        self._soon()

    # ---- to the account, when there is one and a connection
    def _soon(self):
        window.clearTimeout(self._timer)
        self._timer = window.setTimeout(self._sync_js, 1500)
        self._draw_net()

    def _sync(self):
        if not self.d or self.d.get("sent") or not state.me() or state.offline():
            self._draw_net()
            return
        ticks = {k: t for k, t in self.d["ticks"].items() if t.get("t")}
        was = json.dumps(ticks)
        try:
            r = anvil.server.call_s("save_inspection", self.d["key"], {"ticks": ticks, "note": self.d.get("note"), "note_t": self.d.get("note_t") or 0, "name": self.d["name"], "year": self.d["year"]})
        except anvil.server.AppOfflineError:
            self._draw_net()
            return
        if r.get("ok") and was == json.dumps({k: t for k, t in self.d["ticks"].items() if t.get("t")}):
            self.d["sent"] = True
            self._keep()
        elif not r.get("ok"):
            self.net.text = r.get("error") or ""
            return
        self._draw_net()

    def _back_online(self, event=None):
        """The connection is back: if the app was started without one, find out who is here, then send what waited."""
        try:
            if not state.me():
                state.set_me(anvil.server.call_s("get_me"))
            state.set_offline(False)
        except anvil.server.AppOfflineError:
            return
        self._sync()

    def _draw_net(self, event=None):
        if not self.d:
            return
        off = state.offline()
        self.net.role = ["bw-net", "is-off"] if off else ["bw-net"]
        if off:
            self.net.text = "No connection. Carry on: everything is kept on this device" + (" and sent to your account later." if state.me() else ".")
        elif not state.me():
            self.net.text = "Kept on this device."
        else:
            self.net.text = "Kept on this device and in your account." if self.d.get("sent") else "Saving to your account..."
        self.ready.text = "Ready to use without a connection." if window.CC.offline.ready() else self._copy_says

    _copy_says = "Making a copy for use without a connection..."

    def _copied(self, ok):
        if not ok:
            self._copy_says = "This browser can't keep a copy of the app. Print the list if you expect no signal."
        self._draw_net()

    # ---- photos, on this device only
    def _got_photos(self, rows):
        self.photos = {}
        for p in json.loads(rows):
            self.photos.setdefault(p["point"], []).append({"id": p["id"], "data": p["data"]})
        for g in self.groups_panel.get_components():
            for c in getattr(g, "points_panel").get_components():
                c.show_photos(self.photos.get(c.item["key"], []))

    def _photo(self, key, remove=None, **event_args):
        again = anvil.js.report_exceptions(lambda *a: window.CC.photos.list(self.d["key"], anvil.js.report_exceptions(self._got_photos)))
        if remove:
            window.CC.photos.remove(remove, again)
            return

        def got(data):
            if not data:
                state.toast("That picture can't be read here.", "error")
                return
            window.CC.photos.add(self.d["key"], key, data, anvil.js.report_exceptions(kept))

        def kept(pid):
            if not pid:
                state.toast("This browser won't keep photos (private window or full storage).", "error")
            again()
        window.CC.pickPhoto(anvil.js.report_exceptions(got))

    @handle("print_button", "click")
    def print_button_click(self, **event_args):
        window.print()

    @handle("", "show")
    def form_show(self, **event_args):
        window.addEventListener("online", self._online)
        window.addEventListener("offline", self._net)
        if self.d:
            window.CC.offline.save(anvil.js.report_exceptions(self._copied))
            if not self.d.get("sent"):
                self._soon()

    @handle("", "hide")
    def form_hide(self, **event_args):
        window.removeEventListener("online", self._online)
        window.removeEventListener("offline", self._net)
