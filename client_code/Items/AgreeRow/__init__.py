from anvil import *

from ._anvil_designer import AgreeRowTemplate
from ... import router, state

LIKES = {"looks": "the look", "space": "the space", "price": "the price", "drive": "how it drives"}


class AgreeRow(AgreeRowTemplate):
    """One car in the results of #couple: both ratings on one line of five. item = a result + a_name, b_name, first."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        self.name.text = it["name"]
        state.set_attr(self.link, "href", router.href("car", it["id"]))
        self.dom_nodes["a"].style.left = "%d%%" % ((it["a"] - 1) * 25)
        self.dom_nodes["b"].style.left = "%d%%" % ((it["b"] - 1) * 25)
        self.dom_nodes["gap"].style.left = "%d%%" % ((min(it["a"], it["b"]) - 1) * 25)
        self.dom_nodes["gap"].style.width = "%d%%" % (it["gap"] * 25)
        out = [n for n, no in ((it["a_name"], it["a_no"]), (it["b_name"], it["b_no"])) if no]
        self.say.text = "%s %d, %s %d. %s" % (it["a_name"], it["a"], it["b_name"], it["b"],
            ("Ruled out by %s." % " and ".join(out)) if out else ("You agree." if it["gap"] == 0 else ("Close." if it["gap"] == 1 else "Worth a talk: %d apart." % it["gap"])))
        both = [LIKES[k] for k in it["both"]]
        notes = ["You both like %s." % " and ".join(both)] if both else []
        notes += ["%s: \"%s\"" % (n, t) for n, t in ((it["a_name"], it["a_note"]), (it["b_name"], it["b_note"])) if t]
        self.notes.text = "\n".join(notes)
        self.notes.visible = bool(notes)
        self.classes["is-out"] = bool(out)
        self.first.visible = bool(it["first"])
