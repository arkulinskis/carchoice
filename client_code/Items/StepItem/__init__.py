from anvil import *

from ._anvil_designer import StepItemTemplate


class StepItem(StepItemTemplate):
    """One step of the way to a car on #home. item = {n, label, done, now}."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        self.classes["is-done"] = it["done"]
        self.classes["is-now"] = it["now"]
        self.say.text = "done" if it["done"] else ("you are here" if it["now"] else "")
