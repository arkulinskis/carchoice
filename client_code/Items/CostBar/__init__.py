from anvil import *

from ._anvil_designer import CostBarTemplate
from ... import cost, fmt, prefs, router, state

PARTS = ["lost", "energy", "interest", "maintenance", "tyres", "insurance"]


class CostBar(CostBarTemplate):
    """One car on #cost: what it costs over the years, as one bar cut into parts, with the range the estimate may move in.
    item = {car: {id, s}, price (typed, or None), top (the longest bar's high end), a (assumptions), lowest}.
    Raises x-price when another price is typed."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        s, a = it["car"]["s"], it["a"]
        cur = a["currency"]
        name = "%s %s" % (s["make"], s["model"])
        self.name.text = name
        state.set_attr(self.name_link, "href", router.href("car", it["car"]["id"]))
        r = it["r"]
        self.price_box.text = str(int(round(it["price"]))) if it["price"] else (str(int(round(r["price"]))) if r else "")
        state.set_control_attr(self.price_box, "aria-label", "Price of the %s" % name)
        state.set_control_attr(self.price_box, "inputmode", "numeric")
        self.bar.visible = self.sum.visible = r is not None
        if r is None:
            self.parts.text = "No price in the table for this one: type what you'd pay."
            return
        top = it["top"] or 1
        self.sum.text = "%s to %s" % (fmt.money(round(r["low"], -2), cur), fmt.money(round(r["high"], -2), cur))
        self.badge.visible = it["lowest"]
        for k, seg in zip(PARTS, (self.g1, self.g2, self.g3, self.g4, self.g5, self.g6)):
            seg.style["width"] = "%.2f%%" % (100.0 * max(0, r[k] or 0) / top)
        self.spread.style["left"] = "%.2f%%" % (100.0 * r["low"] / top)
        self.spread.style["width"] = "%.2f%%" % (100.0 * (r["high"] - r["low"]) / top)
        words = {"lost": "value lost", "energy": {"ev": "charging", "phev": "fuel and charging"}.get(r["kind"], "fuel"), "interest": "interest",
                 "maintenance": "maintenance", "tyres": "tyres", "insurance": "insurance"}
        self.parts.text = "%s a month. " % fmt.money(round(r["monthly"], -1), cur) + ", ".join(
            "%s %s" % (words[k], fmt.money(round(r[k], -2), cur)) for k in PARTS if r[k]) + (". Left out, no data: %s." % ", ".join(r["missing"]) if r["missing"] else ".")

    def _typed(self):
        v = prefs.number(self.price_box.text)
        if v is False:
            state.toast("The price needs to be a number.", "error")
            return
        self.parent.raise_event("x-price", car_id=self.item["car"]["id"], price=v)

    @handle("price_box", "lost_focus")
    def price_box_lost_focus(self, **event_args):
        r = self.item["r"]
        now = prefs.number(self.price_box.text)
        if now != (int(round(self.item["price"] or (r["price"] if r else 0))) or None):
            self._typed()

    @handle("price_box", "pressed_enter")
    def price_box_pressed_enter(self, **event_args):
        self._typed()
