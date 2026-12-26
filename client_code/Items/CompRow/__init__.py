from anvil import *

from ._anvil_designer import CompRowTemplate
from ... import fmt, state


class CompRow(CompRowTemplate):
    """One of the member's ads behind a price check: asked, then what a year and distance on par with THIS ad would make it.
    item = an entry of get_comparables()["ads"] + currency, low, span (for the dot on the line)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        cur = it["currency"]
        me = it["this"]
        self.row.classes["is-this"] = me
        self.title.text = ("This ad: " if me else "") + it["title"]
        state.set_attr(self.link, "href", it["url"])
        self.facts.text = " · ".join(x for x in [it["host"], str(it["year"]), fmt.km(it["km"]) or "distance not given"] if x)
        self.asked.text = fmt.money(it["price"], cur)
        self.by_year.text = self._delta(it["by_year"], cur, "same year")
        self.by_km.text = "not counted" if it["by_km"] is None else self._delta(it["by_km"], cur, "same distance")
        self.same.text = fmt.money(round(it["same"], -1), cur)
        self.dom_nodes["dot"].style.left = "%d%%" % round(100.0 * (it["same"] - it["low"]) / it["span"]) if it["span"] else "50%"

    @staticmethod
    def _delta(v, cur, none):
        return none if abs(v) < 5 else ("+" if v > 0 else "-") + fmt.money(abs(round(v, -1)), cur)
