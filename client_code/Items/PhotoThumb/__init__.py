from anvil import *

from ._anvil_designer import PhotoThumbTemplate
from ... import state


class PhotoThumb(PhotoThumbTemplate):
    """A photo kept on this device: item = {id, data}. Raises x-remove."""

    def __init__(self, **properties):
        super().__init__(**properties)
        state.set_attr(self.img, "src", self.item["data"])

    @handle("del_button", "click")
    def del_button_click(self, **event_args):
        self.parent.raise_event("x-remove", photo_id=self.item["id"])
