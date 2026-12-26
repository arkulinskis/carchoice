import anvil.server
from anvil import *

from ._anvil_designer import SafetyCardTemplate
from ... import state

SHOW = 4  # recalls shown before "Show all"


class SafetyCard(SafetyCardTemplate):
    """The car page's "Recalls & complaints" from NHTSA (server Safety.car_safety), for a model year the person picks.
    Loads quietly once the page is on screen; says so when NHTSA can't be reached or has nothing on record.
    Call set_car(car) once with the car dict from get_car."""

    def __init__(self, **properties):
        self.car: dict = {}
        self.data: dict = {}
        self.gen_from: int = 0
        self.this = 2026
        self.all = False
        self._shown = False
        super().__init__(**properties)
        state.set_control_attr(self.year_dd, "aria-label", "Model year")
        state.live(self.status)
        state.set_attr(self.nhtsa_link, "rel", "noopener")
        self._clear()

    def set_car(self, car):
        import datetime
        self.car = car
        s = car.get("specs") or {}
        this = datetime.date.today().year
        years = list(range(this + 1, this - 13, -1))
        self.year_dd.items = [str(y) for y in years]
        start = s.get("year_from")
        self.gen_from = int(start) if isinstance(start, (int, float)) else 0
        self.this = this
        self.year_dd.selected_value = str(this - 2)  # owners have had two years to report problems
        state.set_control_attr(self.year_dd, "aria-label", "Model year")
        regions = s.get("regions") or []
        self.us = (not regions) or ("North America" in regions)
        self.nhtsa_link.url = "https://www.nhtsa.gov/recalls"
        if self._shown:
            self._load()

    @handle("", "show")
    def form_show(self, **event_args):
        if not self._shown:
            self._shown = True
            if self.car:
                self._load()

    def _clear(self):
        self.figs.visible = False
        self.serious.visible = False
        self.top_box.visible = False
        self.recall_box.visible = False
        self.caveat.visible = False
        self.retry_button.visible = False

    def _load(self):
        if not self.car:
            return
        self._clear()
        year = self.year_dd.selected_value
        self.status.text = "Checking NHTSA's records for the %s %s…" % (year, self.car["name"])
        try:
            r = anvil.server.call_s("car_safety", self.car["id"], year)
        except Exception:
            r = {"ok": False, "error": "Couldn't reach CarChoice's server. Check your connection and try again."}
        if not r or not r.get("ok"):
            self.status.text = str((r or {}).get("error") or "That didn't work.")
            self.retry_button.visible = True
            return
        self.data = r
        self.all = False
        self._draw()

    def _draw(self):
        r = self.data
        name = "%s %s" % (r["year"], self.car["name"])
        if r.get("url"):
            self.nhtsa_link.url = r["url"]
        c = r["complaints"]
        nothing = not r["recall_count"] and not c["count"]
        if nothing:
            msg = "NHTSA has no recalls or complaints on record for the %s." % name
            if int(r["year"]) >= self.this - 1:
                msg += " New model years often have none yet: try an earlier year."
            elif not r.get("matched"):
                msg += " It may list this model under another name" + ("" if self.us else ", or the model isn't sold in the US") + ": check nhtsa.gov."
            self.status.text = msg
            return
        gen = ""
        if self.gen_from and int(r["year"]) < self.gen_from:
            gen = ". That's the generation before the current one (new since %d)" % self.gen_from
        self.status.text = "%s%s%s" % (name, "" if r.get("matched") else " (closest NHTSA match: %s)" % r["model"], gen)
        self.figs.visible = True
        self.n_recalls.text = str(r["recall_count"])
        self.n_complaints.text = "?" if c.get("unknown") else str(c["count"])
        bits = ["NHTSA files this model's complaints under other names, so they can't be counted here: open its page below"] if c.get("unknown") else []
        for n, what in ((c["crashes"], "a crash"), (c["fires"], "a fire")):
            if n:
                bits.append("%s %s" % (state.plural(n, "complaint mentions", "complaints mention"), what))
        if c["injuries"]:
            bits.append(state.plural(c["injuries"], "injury", "injuries") + " reported")
        self.serious.text = ("; ".join(bits) + ".") if bits else ""
        self.serious.visible = bool(bits)
        top = c.get("top") or []
        most = max([n for _, n in top] or [1])
        self.top_box.visible = bool(top)
        self.top_panel.items = [{"name": k, "n": n, "share": round(100.0 * n / most)} for k, n in top]
        recalls = r.get("recalls") or []
        self.recall_box.visible = bool(recalls)
        self.recall_panel.items = recalls if self.all else recalls[:SHOW]
        self.more_button.visible = len(recalls) > SHOW and not self.all
        self.more_button.text = "Show all %d recalls" % len(recalls)
        self.caveat.visible = True

    @handle("year_dd", "change")
    def year_dd_change(self, **event_args):
        self._load()

    @handle("retry_button", "click")
    def retry_button_click(self, **event_args):
        self._load()

    @handle("more_button", "click")
    def more_button_click(self, **event_args):
        self.all = True
        self._draw()
