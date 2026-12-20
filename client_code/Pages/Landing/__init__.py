from anvil import *
import anvil.js
from anvil.js import window

from ._anvil_designer import LandingTemplate
from ... import catalog, state

# The app's video on the Addanapp YouTube channel (APP_MAKER/youtube/manifest.json), the first frame in the Watch section.
YT_VIDEO = "3YTbiKUfdAg"
# The step-by-step how-to video (APP_MAKER/youtube/watch_both.py), the second frame in the Watch section.
YT_HOWTO = "uJzdyEFVJgs"


class Landing(LandingTemplate):
    """#landing, the front page (Persuade): the promise, the live example (Components/HeroDemo), the Watch section
    (pitch + how-to videos, click-to-play), how it works, features, where the data comes from, FAQ. Static copy lives in
    the template. After it shows, the catalogue is fetched quietly so Explore opens at once, and the real model count replaces the placeholder."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        if state.me():
            state.set_attr(self.signup_link, "href", "#picks")
            anvil.js.get_dom_node(self.signup_link).textContent = "Your five"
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
        n = catalog.count()
        if n:
            self.count_label.text = "%d models in the table" % n
