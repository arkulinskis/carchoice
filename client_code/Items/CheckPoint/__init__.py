from anvil import *

from ._anvil_designer import CheckPointTemplate
from ... import prefs, state


class CheckPoint(CheckPointTemplate):
    """One point of the inspection. item = {key, title, detail, src (name), url, tick ({s, n, c}), photos: [{id, data}]}; the tick is
    changed in place and x-tick is raised. "ok" = fine, "bad" = a problem (then: note, cost, photo), "na" = couldn't check."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        self.t = it["tick"]
        self.source.visible = bool(it.get("url"))
        if it.get("url"):
            state.set_attr(self.source, "href", it["url"])
            self.src_name.text = it["src"]
        state.set_attr(self.group, "aria-label", it["title"])
        self.note_box.text, self.cost_box.text = self.t.get("n") or "", str(int(self.t["c"])) if self.t.get("c") else ""
        state.set_control_attr(self.cost_box, "inputmode", "numeric")
        self.photos_panel.items = it["photos"]
        self.photos_panel.add_event_handler("x-remove", self._unphoto)
        self._draw()

    def _draw(self):
        s = self.t.get("s") or ""
        for k, b in (("ok", self.b_ok), ("bad", self.b_bad), ("na", self.b_na)):
            state.set_attr(b, "aria-pressed", "true" if s == k else "false")
        self.row.classes["is-bad"] = s == "bad"
        self.row.classes["is-done"] = s in ("ok", "na")
        self.more.visible = s == "bad"

    def tick_click(self, event):
        k = str(event.currentTarget.getAttribute("data-s"))
        self.t["s"] = "" if self.t.get("s") == k else k
        self._draw()
        self.parent.raise_event("x-tick", key=self.item["key"])

    @handle("note_box", "change")
    def note_box_change(self, **event_args):
        self.t["n"] = self.note_box.text or ""
        self.parent.raise_event("x-tick", key=self.item["key"], typing=True)

    @handle("note_box", "lost_focus")
    def note_box_lost_focus(self, **event_args):
        if self.t.get("n"):
            self.parent.raise_event("x-tick", key=self.item["key"])   # now the list below follows

    @handle("cost_box", "change")
    def cost_box_change(self, **event_args):
        v = prefs.number(self.cost_box.text)
        if v is not False:
            self.t["c"] = v
            self.parent.raise_event("x-tick", key=self.item["key"])

    @handle("cost_box", "lost_focus")
    def cost_box_lost_focus(self, **event_args):
        v = prefs.number(self.cost_box.text)
        if v is False:
            state.toast("The cost needs to be a number.", "error")

    @handle("photo_button", "click")
    def photo_button_click(self, **event_args):
        self.parent.raise_event("x-photo", key=self.item["key"])

    def _unphoto(self, photo_id, **event_args):
        self.parent.raise_event("x-photo", key=self.item["key"], remove=photo_id)

    def show_photos(self, photos):
        self.photos_panel.items = photos
