from anvil import *

from ._anvil_designer import WinterCardTemplate
from ... import carmath, fmt, prefs, state

QUOTE = "tyre_cad"   # the person's own quote for a set of winter tyres, in Canadian dollars


def quote():
    v = state.store_get(QUOTE)
    return v if isinstance(v, (int, float)) and v > 0 else None


class WinterCard(WinterCardTemplate):
    """The car page's winter score: one number, the three parts it is made of, the formula and Québec's dates. No score when a
    figure is missing. Call set_car(specs) once."""

    def __init__(self, **properties):
        self.specs: dict = {}
        super().__init__(**properties)
        state.set_control_attr(self.quote_box, "inputmode", "numeric")
        self.formula.text = carmath.WINTER_FORMULA
        self.law.text = "%s Read on %s." % (carmath.WINTER_LAW["line"], carmath.WINTER_LAW["seen"])
        state.set_attr(self.law_link, "href", carmath.WINTER_LAW["url"])

    def set_car(self, specs):
        self.specs = specs or {}
        q = quote()
        self.quote_box.text = str(int(q)) if q else ""
        self._draw()

    def _draw(self):
        w = carmath.winter_score(self.specs, quote())
        has = w["score"] is not None
        self.score.text = fmt.value("number", "", 1, w["score"]) if has else "No score"
        self.of.visible = has
        self.parts_box.visible = has
        if not has:
            self.say.text = "The table has no %s for this model, so there is no score." % " and no ".join(w["missing"])
            return
        self.say.text = ("With %s. The %s version gets %s." % (w["drive"], w["other"], fmt.value("number", "", 1, w["base"]))) if w["base"] is not None else "With %s, the only drive in the table." % w["drive"]
        self.parts_panel.items = [{"left": "%s: %s" % (n, why), "right": "%s of %d" % (fmt.value("number", "", 1, p), of)} for n, p, of, why in w["parts"]]

    @handle("quote_box", "lost_focus")
    def quote_box_lost_focus(self, **event_args):
        v = prefs.number(self.quote_box.text)
        if v is False or (v and not 100 <= v <= 10000):
            state.toast("A set usually costs between CA$100 and CA$10,000.", "error")
            return
        state.store_set(QUOTE, v or 0)
        self._draw()

    @handle("quote_box", "pressed_enter")
    def quote_box_pressed_enter(self, **event_args):
        self.quote_box_lost_focus()
