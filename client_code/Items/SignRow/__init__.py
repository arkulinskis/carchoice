from anvil import *

from ._anvil_designer import SignRowTemplate


class SignRow(SignRowTemplate):
    """A warning sign found in an ad: item = {words, say}."""

    def __init__(self, **properties):
        super().__init__(**properties)
        self.words.text = "\"%s\"" % self.item["words"]
