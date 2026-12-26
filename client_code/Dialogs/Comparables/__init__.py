from anvil import *

from ._anvil_designer import ComparablesTemplate
from ... import fmt, state


class Comparables(ComparablesTemplate):
    """Everything behind one ad's price verdict: which of the member's ads count, how each one was evened out, which were left
    out and why, and the anonymous total of all members. listing_id = the ad. Closes with "add" to save another one."""

    def __init__(self, listing_id, **properties):
        super().__init__(**properties)
        state.heading(self.heading, 2)
        r = state.call("get_comparables", listing_id)
        self.found = r is not None
        if r is None:
            self.body.visible = False
            return
        li, cur, ads, sc = r["listing"], r["currency"], r["ads"], r["score"]
        name = li["car_name"] or "this car"
        why_not = r.get("why_not")
        n = len(ads)
        if why_not:
            self.verdict.text = "Not enough data"
            self.say.text = "This ad still needs %s before it can be compared." % " and ".join(why_not)
        elif not sc or not sc["enough"]:
            self.verdict.text = "Not enough data"
            more = r["need"] - n
            self.say.text = "You have %s of the %s here. From %d on there is a fair price and a verdict: %d more to go." % (state.plural(n, "ad"), name, r["need"], more)
        else:
            self.verdict.text = "%s at %s" % (sc["verdict"], fmt.money(li["price"], cur))
            gap = li["price"] - sc["fair"]
            self.say.text = "The middle of your %d ads, brought to %s%s, is %s. This one asks %s." % (
                n, li["year"], (" and " + fmt.km(li["km"])) if li["km"] is not None else "", fmt.money(sc["fair"], cur),
                "about the same" if abs(gap) < 100 else "%s %s" % (fmt.money(abs(gap), cur), "more" if gap > 0 else "less"))
        vals = [a["same"] for a in ads]
        low, span = (min(vals), max(vals) - min(vals)) if vals else (0, 0)
        self.ads_panel.items = [dict(a, currency=cur, low=low, span=span) for a in ads]
        self.table.visible = bool(ads)
        self.rule.visible = bool(ads)
        self.rule.text = "How it's evened out: %d%% of the value per year of age, %d%% per 10,000 km. The cheapest on par comes first. A guide among the ads you found, not a valuation." % (r["year_pct"], r["km_pct"])
        out = r["left_out"]
        self.out_box.visible = bool(out)
        self.out_panel.items = [{"left": x["title"], "right": x["why"]} for x in out]
        e = r["everyone"]
        self.all_box.visible = bool(e)
        if e:
            self.everyone.text = ("The %d ads members saved for this model, brought to the same year and distance, sit around %s. Links and notes stay private; only this total is shared."
                                  % (e["ads"], fmt.money(e["middle"], cur))) if e["enough"] else \
                "Not enough data yet: this total appears from %d ads saved by %d different people. Until then it stays empty, so nobody's ad can be guessed." % (e["need"], e["people"])
        self.add_button.visible = not (sc and sc["enough"])

    @handle("add_button", "click")
    def add_button_click(self, **event_args):
        self.raise_event("x-close-alert", value="add")

    @handle("close_button", "click")
    def close_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=None)
