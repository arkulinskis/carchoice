from anvil import *

from ._anvil_designer import WatchAdTemplate
from ... import fmt, state

WORDS = {"new": "you saved it", "same": "same price", "lower": "price went down", "higher": "price went up", "gone": "the ad was gone", "back": "the ad was back"}


class WatchAd(WatchAdTemplate):
    """Look at one ad again and see its history. listing = an item from list_listings. Closes with True when something changed."""

    def __init__(self, listing, **properties):
        super().__init__(**properties)
        self.changed = False
        state.heading(self.heading, 2)
        self.row_panel.add_event_handler("x-checked", self._checked)
        self._draw(listing)

    def _draw(self, li):
        self.row_panel.items = [li]
        w = li["watch"]
        lines = [{"left": state.short_date(li["created"]), "right": "you saved it" + (", %s" % fmt.money(w["first_price"], li["currency"]) if w["first_price"] else "")}]
        for c in w["checks"]:
            lines.append({"left": state.short_date(c["at"]), "right": WORDS.get(c["result"], c["result"]) + (", %s" % fmt.money(c["price"], li["currency"]) if c["price"] and c["result"] != "gone" else "")})
        self.history_panel.items = list(reversed(lines))

    def _checked(self, listing, **event_args):
        self.changed = True
        self._draw(listing)

    @handle("close_button", "click")
    def close_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=self.changed)
