from anvil import *
import anvil.js
from anvil.js import window

from ._anvil_designer import ShaperTemplate


class Shaper(ShaperTemplate):
    """The landing page's car without a brand (theme/assets/cc-shape.js): three sliders and the driven wheels shape it while the
    number of real models that fit falls. "Show these cars" opens Explore with exactly those filters. The page calls
    set_data(catalogue text) once it has arrived; until then the car moves but the count waits."""

    def __init__(self, **properties):
        self._api = None
        self._json = None
        super().__init__(**properties)

    @handle("", "show")
    def form_show(self, **event_args):
        cc = getattr(window, "CC", None)
        if self._api is None and cc and getattr(cc, "shaper", None):
            self._api = cc.shaper(self.dom_nodes["host"], anvil.js.report_exceptions(self._open))
            if self._json:
                self._api.data(self._json)

    def set_data(self, text):
        self._json = text
        if self._api is not None and text:
            self._api.data(text)

    def _open(self, encoded):
        window.location.hash = "#explore" + ("/" + encoded if encoded else "")

    @handle("", "hide")
    def form_hide(self, **event_args):
        if self._api is not None:
            self._api.destroy()
            self._api = None
