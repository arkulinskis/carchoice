from anvil import *

from ._anvil_designer import InspectRowTemplate
from ... import router, state


class InspectRow(InspectRowTemplate):
    """An inspection to go on with, on #inspect: item = {name, when, sum: {ok, bad, left}, args, id or None}. Raises x-delete."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        s = it["sum"]
        self.name.text = it["name"]
        self.facts.text = "%d fine, %s, %d still open%s" % (s["ok"], state.plural(s["bad"], "problem"), s["left"], (" · " + it["when"]) if it["when"] else "")
        state.set_attr(self.link, "href", router.href("inspect", *it["args"]))
        state.set_control_attr(self.del_button, "aria-label", "Delete the inspection of %s" % it["name"])

    @handle("del_button", "click")
    def del_button_click(self, **event_args):
        self.parent.raise_event("x-delete", item=self.item)
