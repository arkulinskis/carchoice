from anvil import *

from ._anvil_designer import RoundRowTemplate
from ... import router, state


class RoundRow(RoundRowTemplate):
    """An earlier round of rating together: item from couple_mine()."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        self.cars.text = ", ".join(it["cars"])
        self.status.text = "%s · %s" % (state.short_date(it["created"]), "ended" if it["ended"] else ("both done" if it["both"] else "waiting"))
        self.link.visible = not it["ended"]
        state.set_attr(self.link, "href", router.href("couple", it["token"]))
