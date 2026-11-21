import anvil.js
import anvil.server
from anvil import *

from ._anvil_designer import CompareTemplate
from ... import cost, fmt, picks, state


class Compare(CompareTemplate):
    """#compare: the five side by side, one row per spec; the best value in each row is marked."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        state.heading(self.title, 1)
        ids = picks.ids()
        self.data: dict = {"cars": [], "rows": []}
        if len(ids) >= 2:
            self.data = anvil.server.call("compare_cars", ids)
        n = len(self.data["cars"])
        self.empty.visible = n < 2
        self.table_box.visible = n >= 2
        self.diff_box.visible = n >= 2
        self.cost_button.visible = n >= 2
        self.sub.text = ("%d cars, %d specs. The best value in each row is marked; specs are approximate." % (n, len(self.data["rows"]))) if n >= 2 else ""
        anvil.js.get_dom_node(self.table).style.setProperty("--n", str(n))
        self._draw()

    def _draw(self):
        cars, n = self.data["cars"], len(self.data["cars"])
        if n < 2:
            return
        u = fmt.units()
        self.u_metric.classes["on"] = u == "metric"
        self.u_imperial.classes["on"] = u == "imperial"
        rows = [{"kind": "head", "label": "", "values": [c["name"] for c in cars], "n": n}]
        rows += self._cost_rows(cars, n)
        group = None
        for r in self.data["rows"]:
            vals = r["values"]
            if self.diff_box.checked and len(set(str(v) for v in vals)) == 1:
                continue
            if r["group"] != group:
                group = r["group"]
                rows.append({"kind": "group", "label": group, "n": n})
            unit = fmt.unit_label(r["unit"], u)
            label = r["label"] + ((" (%s)" % unit) if unit and r["unit"] != "USD" else "")
            rows.append({"kind": "row", "label": label, "values": vals, "best": r["best"], "n": n, "unit": r["unit"],
                         "dec": r["dec"], "vkind": r["kind"]})
        self.rows_panel.items = rows
        self.cost_button.visible = n >= 2

    def _cost_rows(self, cars, n):
        """The "Cost to own" group (cost.py): what each car costs over the person's years, cheapest marked best."""
        a = cost.get()
        est = [cost.estimate(c, a) for c in cars]
        if not any(est):
            return []
        years = int(a.get("years") or 5)
        out = [{"kind": "group", "label": "Cost to own at base price: %s, %s (estimate)" % (state.plural(years, "year"), "new" if a.get("new", True) else "used"), "n": n}]
        for key, label in cost.ROWS:
            vals = [(e[key] if e else None) for e in est]
            if self.diff_box.checked and len(set(str(v) for v in vals)) == 1:
                continue
            nums = [v for v in vals if isinstance(v, (int, float))]
            best = []
            if len(nums) > 1 and len(set(round(v) for v in nums)) > 1 and key != "insurance":
                low = min(nums)
                best = [i for i, v in enumerate(vals) if v == low]
            vals = [round(v) if isinstance(v, (int, float)) else None for v in vals]
            out.append({"kind": "row", "label": label, "values": vals, "best": best, "n": n, "unit": "USD", "dec": 0, "vkind": "number"})
        return out

    @handle("cost_button", "click")
    def cost_button_click(self, **event_args):
        from ...Dialogs.CostSettings import CostSettings
        if alert(CostSettings(), buttons=[], role="app-dialog", large=True):
            self._draw()

    def units_click(self, event):
        fmt.set_units(str(event.currentTarget.getAttribute("data-u")))
        self._draw()

    @handle("diff_box", "change")
    def diff_box_change(self, **event_args):
        self._draw()
