import json

import anvil.js
import anvil.server
from anvil import *
from anvil.js import window

from ._anvil_designer import CompareTemplate
from ... import carmath, catalog, cost, fmt, picks, router, state
from ...Components.WinterCard import quote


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
        self.sizes_box.visible = n >= 2
        known = {c["id"]: c for c in catalog.specs([c["id"] for c in self.data["cars"]])} if n >= 2 else {}
        self.full = [known.get(c["id"]) or {"id": c["id"], "s": {}} for c in self.data["cars"]]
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
        rows += self._winter_rows(n)
        self._silhouettes()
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
        est = [cost.estimate(c["s"], a) for c in self.full]
        if not any(est):
            return []
        years = int(a.get("years") or 5)
        out = [{"kind": "group", "label": "Cost to own at base price, %s, %s (estimate)" % (state.plural(years, "year"), "new" if a.get("new", True) else "used"), "n": n}]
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
            out.append({"kind": "row", "label": label, "values": vals, "best": best, "n": n, "unit": "USD" if a["currency"] == "USD" else a["currency"], "dec": 0, "vkind": "number"})
        return out

    def _winter_rows(self, n):
        """The winter score of each, and what is left of an electric range (carmath.py; the car page shows the formula)."""
        q = quote()
        s = [carmath.winter_score(c["s"], q)["score"] for c in self.full]
        out: list = [{"kind": "group", "label": "Winter (our formula, see any car's page)", "n": n}]
        known = [x for x in s if x is not None]
        out.append({"kind": "row", "label": "Winter score, of 10", "values": s, "n": n, "unit": "", "dec": 1, "vkind": "number",
                    "best": [i for i, x in enumerate(s) if x == max(known)] if len(set(known)) > 1 else []})
        r = [carmath.winter_range(c["s"]) for c in self.full]
        if any(r):
            out.append({"kind": "row", "label": "Electric range at -7 to -15 °C", "n": n, "best": [], "vkind": "text", "unit": "", "dec": 0,
                        "values": [("%s to %s (from %s)" % (fmt.km(round(x["low"], -1)), fmt.km(round(x["high"], -1)), x["basis"])) if x else None for x in r]})
        if self.diff_box.checked:
            out = [x for x in out if x["kind"] == "group" or len(set(str(v) for v in list(x["values"]))) > 1]
        return out if len(out) > 1 else []

    def _silhouettes(self):
        shapes = [dict(x, href=router.href("car", x["id"])) for x in (catalog.shape(c) for c in self.full) if x]
        window.CC.silhouettes(self.dom_nodes["sizes"], json.dumps({"cars": shapes, "imperial": fmt.units() == "imperial"}))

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
