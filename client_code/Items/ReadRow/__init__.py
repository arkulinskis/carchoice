from anvil import *

from ._anvil_designer import ReadRowTemplate


class ReadRow(ReadRowTemplate):
    """One thing read in an ad on #paste: item = {label, value or "", words, from}. Empty stays empty and says so."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        self.value.text = it["value"] or "Not found"
        self.classes["is-empty"] = not it["value"]
        self.words.text = ("%s: \"%s\"" % ("In the address" if it["from"] == "address" else "In the ad", it["words"])) if it["value"] else it["words"]
