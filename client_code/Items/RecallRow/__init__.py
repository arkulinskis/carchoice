from anvil import *

from ._anvil_designer import RecallRowTemplate


class RecallRow(RecallRowTemplate):
    """One NHTSA recall in Components/SafetyCard (opens to show what's wrong, the risk and the fix).
    item = {id, date, component, summary, consequence, remedy, park}."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        self.dom_nodes["date"].textContent = it.get("date") or ""
        self.dom_nodes["comp"].textContent = it.get("component") or "Recall"
        self.dom_nodes["park"].style.display = "" if it.get("park") else "none"
        self.consequence.text = ("Risk: " + it["consequence"]) if it.get("consequence") else ""
        self.consequence.visible = bool(it.get("consequence"))
        self.remedy.text = ("Fix: " + it["remedy"]) if it.get("remedy") else ""
        self.remedy.visible = bool(it.get("remedy"))
        self.campaign.text = ("NHTSA campaign " + it["id"]) if it.get("id") else ""
