import json

from anvil import *

from ._anvil_designer import CostTemplate
from ... import catalog, cost, fmt, picks, state

PRICES = "cost.prices"


class Cost(CostTemplate):
    """#cost: what each of the five costs to own, one bar per car on one scale, with the range the estimate may move in and every
    assumption in sight. Works for visitors too (their five live in this browser)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        state.heading(self.title, 1)
        self.bars_panel.add_event_handler("x-price", self._price)
        self.cars = catalog.specs(picks.ids())
        self.empty.visible = not self.cars
        self.body.visible = bool(self.cars)
        self._draw()

    def _prices(self):
        try:
            p = json.loads(state.store_get(PRICES) or "{}")
        except Exception:
            p = {}
        return p if isinstance(p, dict) else {}

    def _draw(self):
        if not self.cars:
            return
        a, typed = cost.get(), self._prices()
        cur = a["currency"]
        rows = []
        for c in self.cars:
            p = typed.get("%s|%s" % (c["id"], cur))
            rows.append({"car": c, "price": p, "r": cost.estimate(c["s"], a, p), "a": a})
        rs = [x["r"] for x in rows if x["r"]]
        top = max([r["high"] for r in rs] or [1])
        low = min([r["total"] for r in rs] or [0])
        for x in rows:
            x["top"], x["lowest"] = top, bool(x["r"] and len(rs) > 1 and x["r"]["total"] == low)
        rows.sort(key=lambda x: x["r"]["total"] if x["r"] else 10 ** 9)
        years = int(a["years"])
        self.title.text = "What your %s cost over %s" % ("car would" if len(rows) == 1 else {2: "two", 3: "three", 4: "four", 5: "five"}[len(rows)], state.plural(years, "year"))
        self.assume.text = cost.summary_line(a)
        self.bars_panel.items = rows
        near = len(rs) > 1 and sorted(r["low"] for r in rs)[1] <= min(rs, key=lambda r: r["total"])["high"]
        self.close.visible = near
        self.fx_note.visible = cur != "USD"
        self.fx_note.text = "Base prices are US dollars, turned into %s at %s. That is not the price in your country's showroom: type the price you were quoted." % (cur, ("%.3f" % float(a["fx"])).rstrip("0").rstrip("."))

    def _price(self, car_id, price, **event_args):
        typed = self._prices()
        key = "%s|%s" % (car_id, cost.get()["currency"])
        if price:
            typed[key] = price
        else:
            typed.pop(key, None)
        state.store_set(PRICES, json.dumps(typed))
        self._draw()

    @handle("settings_button", "click")
    def settings_button_click(self, **event_args):
        from ...Dialogs.CostSettings import CostSettings
        if alert(CostSettings(), buttons=[], role="app-dialog", large=True):
            self._draw()
