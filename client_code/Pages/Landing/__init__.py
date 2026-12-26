from anvil import *
import anvil.js
import anvil.server
from anvil.js import window

from ._anvil_designer import LandingTemplate
from ... import catalog, state

# The app's video on the Addanapp YouTube channel (APP_MAKER/youtube/manifest.json), the first frame in the Watch section.
YT_VIDEO = "3YTbiKUfdAg"
# The step-by-step how-to video (APP_MAKER/youtube/watch_both.py), the second frame in the Watch section.
YT_HOWTO = "uJzdyEFVJgs"


class Landing(LandingTemplate):
    """#landing, the front page: a car to shape (Components/Shaper), the way from the table to the keys, a worked example of the
    price check, what is free, where the numbers come from, and the two videos (click-to-play). Static copy lives in the
    template. After it shows, the catalogue is fetched quietly: the shaper counts with it and Explore opens at once."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        if state.me():
            state.set_attr(self.signup_link, "href", "#home")
            anvil.js.get_dom_node(self.signup_link).textContent = "Go to this week"
        self._warm = anvil.js.report_exceptions(self._prefetch)
        self.dom_nodes["yt_cover"].addEventListener("click", self._play)
        self.dom_nodes["yt_cover_howto"].addEventListener("click", self._play_howto)

    def _embed(self, node, video, title):
        """Swap a video's cover for YouTube's player (privacy-enhanced); nothing loads from YouTube before this click."""
        self.dom_nodes[node].innerHTML = (
            '<iframe src="https://www.youtube-nocookie.com/embed/' + video + '?autoplay=1&rel=0&playsinline=1" '
            'title="' + title + '" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen '
            'referrerpolicy="strict-origin-when-cross-origin"></iframe>')

    def _play(self, event):
        self._embed("yt_frame", YT_VIDEO, "CarChoice video")

    def _play_howto(self, event):
        self._embed("yt_frame_howto", YT_HOWTO, "CarChoice how-to video")

    @handle("", "show")
    def form_show(self, **event_args):
        window.setTimeout(self._warm, 600)

    def _prefetch(self):
        catalog.prefetch()
        if catalog.count():
            self.shaper.set_data(catalog.text())
        try:
            s = anvil.server.call_s("lifetime_status")
        except anvil.server.AppOfflineError:
            return
        if s.get("gate"):
            self.price_line.text = "$%s once" % int(s["price"])
            self.price_more.text = "For the buying kit. Not per report, not per car, no subscription. No ads, no cut from any sale."
