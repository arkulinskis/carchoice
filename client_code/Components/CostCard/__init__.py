from anvil import *

from ._anvil_designer import CostCardTemplate
from ... import cost, fmt, state

PARTS = ["lost", "energy", "interest", "maintenance", "insurance", "tyres"]


class CostCard(CostCardTemplate):
    """The car page's "Cost to own": value lost, fuel or charging, loan interest, maintenance and insurance over the
    years the person keeps the car, from their own assumptions (cost.py, Dialogs/CostSettings). The price box starts
    at the model's base price; a used buyer types the listing price. Call set_car(specs) once."""

    def __init__(self, **properties):
        self.specs: dict = {}
        super().__init__(**properties)
        state.set_control_attr(self.price_box, "aria-label", "Price you'd pay")
        state.live(self.total)

    def set_car(self, specs):
        self.specs = specs or {}
        p = self.specs.get("price")
        self.price_box.text = str(int(round(p * float(cost.get()["fx"])))) if p else ""
        self.price_box.placeholder = "e.g. 28000"
        self._draw()

    def refresh(self):
        """Redraw (after the units changed: miles and gallons or km and litres)."""
        self._draw()

    def _price(self):
        v = self.price_box.text
        try:
            v = float(v) if v not in (None, "") else None
        except (TypeError, ValueError):
            v = None
        return v if v and 0 < v < 10 ** 8 else None

    def _draw(self):
        a = cost.get()
        r = cost.estimate(self.specs, a, self._price() or 0) if self._price() else None
        base = self.specs.get("price")
        cur = a["currency"]
        fx = "" if cur == "USD" else ", about %s" % fmt.money(round(base * float(a["fx"]), -2), cur) if base else ""
        self.price_hint.text = ("Base price new: %s in the US%s. Buying used? Type the listing's price." % (fmt.money(base), fx)) if base else "Type the price of the car or listing."
        self.assume.text = cost.summary_line(a)
        self.empty.visible = r is None
        for comp in (self.bar, self.total, self.total_l, self.monthly):
            comp.visible = r is not None
        kind = cost.kind_of(self.specs)
        self.dom_nodes["energy_l"].textContent = {"ev": "Charging", "phev": "Fuel + charging"}.get(kind, "Fuel")
        vals = [self.v1, self.v2, self.v3, self.v4, self.v5, self.v6]
        if r is None:
            for v in vals:
                v.text = "–"
            self.note.text = ""
            return
        self.total.text = fmt.money(round(r["total"], -2), cur)
        self.total_l.text = "over %s, after what you get back when you sell. Likely between %s and %s" % (state.plural(r["years"], "year"), fmt.money(round(r["low"], -2), cur), fmt.money(round(r["high"], -2), cur))
        self.monthly.text = "≈ %s a month" % fmt.money(round(r["monthly"], -1), cur)
        whole = sum((r[k] or 0) for k in PARTS) or 1
        for v, seg, k in zip(vals, (self.b1, self.b2, self.b3, self.b4, self.b5, self.b6), PARTS):
            v.text = fmt.money(round(r[k], -1), cur) if r[k] is not None else "No data"
            seg.style["flex-grow"] = str(round(max(0, r[k] or 0) / whole * 1000))
        notes = ["Worth about %s when you sell." % fmt.money(round(r["left"], -2), cur)]
        if r["missing"]:
            notes.append("Not in the data for this model yet, so left out of the total: %s." % " and ".join(r["missing"]))
        notes.append("An estimate from your assumptions and approximate specs, not a quote.")
        self.note.text = " ".join(notes)

    @handle("price_box", "change")
    def price_box_change(self, **event_args):
        self._draw()

    @handle("settings_button", "click")
    def settings_button_click(self, **event_args):
        from ...Dialogs.CostSettings import CostSettings
        if alert(CostSettings(), buttons=[], role="app-dialog", large=True):
            self._draw()
