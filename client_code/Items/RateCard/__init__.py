from anvil import *

from ._anvil_designer import RateCardTemplate
from ... import fmt, state

LIKES = {"looks": "The look", "space": "The space", "price": "The price", "drive": "How it drives"}


class RateCard(RateCardTemplate):
    """One car to rate on #couple: 1 to 5, what you like, "not this one" and a note. item = {car, mine, locked}. Changes go into
    item["mine"] and raise x-rated."""

    def __init__(self, **properties):
        super().__init__(**properties)
        c, self.m = self.item["car"], self.item["mine"]
        self.name.text, self.facts.text = c["name"], fmt.facts(c)
        state.set_attr(self.rate_group, "aria-label", "How much do you want the %s?" % c["name"])
        self.no_box.checked = bool(self.m.get("no"))
        self.note_box.text = self.m.get("note") or ""
        state.set_control_attr(self.note_box, "aria-label", "Your note on the %s" % c["name"])
        self._draw()

    def _draw(self):
        s = self.m.get("stars") or 0
        for i, b in enumerate((self.r1, self.r2, self.r3, self.r4, self.r5)):
            state.set_attr(b, "aria-pressed", "true" if i + 1 == s else "false")
        for k, b in (("looks", self.l1), ("space", self.l2), ("price", self.l3), ("drive", self.l4)):
            state.set_attr(b, "aria-pressed", "true" if k in (self.m.get("likes") or []) else "false")
        self.card.classes["is-rated"] = s > 0

    def _changed(self):
        self._draw()
        self.parent.raise_event("x-rated")

    def rate_click(self, event):
        self.m["stars"] = int(event.currentTarget.getAttribute("data-n"))
        self._changed()

    def like_click(self, event):
        k = str(event.currentTarget.getAttribute("data-k"))
        have = list(self.m.get("likes") or [])
        self.m["likes"] = [x for x in have if x != k] if k in have else have + [k]
        self._changed()

    @handle("no_box", "change")
    def no_box_change(self, **event_args):
        self.m["no"] = self.no_box.checked
        self._changed()

    @handle("note_box", "lost_focus")
    def note_box_lost_focus(self, **event_args):
        if (self.note_box.text or "") != (self.m.get("note") or ""):
            self.m["note"] = self.note_box.text or ""
            self._changed()
