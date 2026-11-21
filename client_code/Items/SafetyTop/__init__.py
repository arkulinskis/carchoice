from anvil import *

from ._anvil_designer import SafetyTopTemplate


class SafetyTop(SafetyTopTemplate):
    """One part of the car owners complained about most (Components/SafetyCard). item = {name, n, share 0-100}."""

    def __init__(self, **properties):
        super().__init__(**properties)
        self.count.text = str(self.item["n"])
        self.fill.style["width"] = "%d%%" % max(3, int(self.item.get("share") or 0))
