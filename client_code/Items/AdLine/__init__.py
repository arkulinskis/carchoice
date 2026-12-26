from anvil import *

from ._anvil_designer import AdLineTemplate


class AdLine(AdLineTemplate):
    """A plain two-part line: item = {left, right}, optionally {strong: True}."""

    def __init__(self, **properties):
        super().__init__(**properties)
        self.classes["is-strong"] = bool(self.item.get("strong"))
