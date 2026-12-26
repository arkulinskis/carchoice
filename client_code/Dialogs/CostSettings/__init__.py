from anvil import *

from ._anvil_designer import CostSettingsTemplate
from ... import cost

YEARS = [(str(n) + (" year" if n == 1 else " years"), n) for n in (1, 2, 3, 4, 5, 6, 7, 8, 10, 12)]
TERMS = [("No loan", 0)] + [("%d years" % n, n) for n in (2, 3, 4, 5, 6, 7, 8)]
LIMITS = {"distance": (0, 200000), "fuel": (0, 50), "power": (0, 5), "insurance": (0, 100000), "down": (0, 100),
          "rate": (0, 40), "fx": (0.01, 1000), "tyre_set": (0, 20000)}


class CostSettings(CostSettingsTemplate):
    """The person's cost-to-own assumptions (cost.py). Closes with True when they were saved, else None."""

    def __init__(self, **properties):
        super().__init__(**properties)
        self.a = cost.get()
        imp = self.a["units"] == "imperial"
        self.dom_nodes["dist_cap"].textContent = "Miles a year" if imp else "Kilometres a year"
        self.dom_nodes["fuel_cap"].textContent = "Fuel price per gallon" if imp else "Fuel price per litre"
        self.years_dd.items = YEARS
        self.term_dd.items = TERMS
        self.currency_dd.items = list(cost.CURRENCIES)
        self._fill(self.a)

    def _fill(self, a):
        self.new = bool(a.get("new", True))
        self.years_dd.selected_value = a["years"] if a["years"] in [y[1] for y in YEARS] else 5
        self.term_dd.selected_value = a["term"] if a["term"] in [t[1] for t in TERMS] else 5
        self.distance_box.text = a["distance"]
        self.fuel_box.text = a["fuel"]
        self.power_box.text = a["power"]
        self.insurance_box.text = a["insurance"]
        self.down_box.text = a["down"]
        self.rate_box.text = a["rate"]
        self.currency_dd.selected_value = a["currency"]
        self.fx_box.text = a["fx"]
        self.tyre_box.text = a["tyre_set"] or ""
        self.winter_box.checked = bool(a["winter"])
        self.fx_field.visible = a["currency"] != "USD"
        self._draw_cond()

    @handle("currency_dd", "change")
    def currency_dd_change(self, **event_args):
        cur = self.currency_dd.selected_value
        self.fx_box.text = str(cost.CURRENCIES[cur])
        self.fx_field.visible = cur != "USD"

    def _draw_cond(self):
        self.new_on.classes["on"] = self.new
        self.used_on.classes["on"] = not self.new

    def cond_click(self, event):
        self.new = str(event.currentTarget.getAttribute("data-c")) == "new"
        self._draw_cond()

    def _read(self):
        out = dict(self.a, new=self.new, years=self.years_dd.selected_value or 5, term=self.term_dd.selected_value or 0,
                   currency=self.currency_dd.selected_value or "USD", winter=self.winter_box.checked)
        names = {"distance": "Distance", "fuel": "Fuel price", "power": "Electricity price", "insurance": "Insurance",
                 "down": "Down payment", "rate": "Loan rate", "fx": "The exchange rate",
                 "tyre_set": "The price of a set of tyres"}
        for k, box in (("distance", self.distance_box), ("fuel", self.fuel_box), ("power", self.power_box),
                       ("insurance", self.insurance_box), ("down", self.down_box), ("rate", self.rate_box), ("fx", self.fx_box), ("tyre_set", self.tyre_box)):
            v = box.text
            if v in (None, ""):
                v = 1 if k == "fx" else 0
            try:
                v = float(v)
            except (TypeError, ValueError):
                return None, "%s needs to be a number." % names[k]
            lo, hi = LIMITS[k]
            if v < lo or v > hi:
                return None, "%s looks wrong (%s)." % (names[k], box.text)
            out[k] = v
        return out, None

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        a, err = self._read()
        self.message.visible = bool(err)
        if err:
            self.message.text = err
            return
        cost.save(a)
        self.raise_event("x-close-alert", value=True)

    @handle("reset_button", "click")
    def reset_button_click(self, **event_args):
        self._fill(cost.defaults())

    @handle("cancel_button", "click")
    def cancel_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=None)
