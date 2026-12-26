from anvil import *

from ._anvil_designer import CheckGroupTemplate


class CheckGroup(CheckGroupTemplate):
    """A part of the inspection: item = {title, points: [...]}. Passes x-tick and x-photo up from its points."""

    def __init__(self, **properties):
        super().__init__(**properties)
        self.points_panel.add_event_handler("x-tick", self._tick)
        self.points_panel.add_event_handler("x-photo", self._photo)

    def _tick(self, **event_args):
        self.parent.raise_event("x-tick", key=event_args["key"], typing=event_args.get("typing", False))

    def _photo(self, **event_args):
        self.parent.raise_event("x-photo", key=event_args["key"], remove=event_args.get("remove"))
