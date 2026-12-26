from anvil import *

from ._anvil_designer import RangeCardTemplate
from ... import carmath, fmt, prefs, state

DAY, COLD, HOME = "ev_day_km", "ev_cold", "ev_home"


class RangeCard(RangeCardTemplate):
    """Electric cars only: what is left of the official range in winter, as a range from published tests, against the distance the
    person drives in a day and how they charge. EPA and WLTP are named and never mixed. Call set_car(car name, specs) once."""

    def __init__(self, **properties):
        self.specs: dict = {}
        self.name = ""
        super().__init__(**properties)
        state.set_control_attr(self.day_box, "inputmode", "numeric")

    def set_car(self, name, specs):
        self.name, self.specs = name, specs or {}
        self.box.visible = carmath.winter_range(self.specs) is not None
        self.refresh()

    def refresh(self):
        if not self.box.visible:
            return
        imp = fmt.units() == "imperial"
        self.dom_nodes["day_cap"].textContent = "Miles you drive in a day" if imp else "Kilometres you drive in a day"
        day = state.store_get(DAY) or 50
        self.day_box.text = str(int(round(day * 0.621371 if imp else day)))
        cold, home = state.store_get(COLD) or "deep", state.store_get(HOME) or "socket"
        w = carmath.winter_range(self.specs, cold)
        wltp = w["basis"] == "WLTP"
        self.cold_seg.visible = not wltp
        self.c_deep.classes["on"], self.c_freezing.classes["on"] = cold == "deep", cold == "freezing"
        self.h_socket.classes["on"], self.h_wall.classes["on"], self.h_none.classes["on"] = home == "socket", home == "wall", home == "none"
        self.big.text = "%s to %s" % (self._r(w["low"]), fmt.km(self._ten(w["high"])))
        self.say.text = "left of %s official (%s test), 100%% to empty. %s" % (fmt.km(w["official"]), w["basis"], w["why"])
        src = carmath.RANGE_SOURCES[w["source"]]
        state.set_attr(self.src_link, "href", src["url"])
        self.dom_nodes["src"].textContent = src["name"]
        o = float(w["official"])
        self.dom_nodes["sure"].style.width = "%.1f%%" % (100 * w["low"] / o)
        self.dom_nodes["may"].style.width = "%.1f%%" % (100 * (w["high"] - w["low"]) / o)
        self.dom_nodes["day"].style.left = "%.1f%%" % min(100, 100 * day / o)
        lo, hi = w["low"] * .7, w["high"] * .7   # a day between 80 and 10 percent: what most people use
        if day <= lo:
            text = "Your %s fit in any winter day, even charging only to 80%% and stopping at 10%%." % fmt.km(day)
        elif day <= hi:
            text = "Your %s fit on a good winter day between 80%% and 10%%, not on the worst ones. Charge to full before those, or plan a stop." % fmt.km(day)
        elif day <= w["high"]:
            text = "Your %s need nearly the whole battery in winter. Plan a charging stop." % fmt.km(day)
        else:
            text = "Your %s are more than one winter charge. Plan at least one stop." % fmt.km(day)
        kwh, h1, h2 = carmath.charging(self.specs, day, (100 - w["loss"][1]) / 100.0)
        if home == "socket":
            text += " Putting it back takes up to about %s on a household socket (1.4 kW)%s." % (state.plural(int(round(h1)) or 1, "hour"), ": more than a night" if h1 > 11 else "")
        elif home == "wall":
            text += " Putting it back takes up to about %s on a home charger (7 kW)." % state.plural(int(round(h2 + .4)) or 1, "hour")
        else:
            trips = max(1, int(lo // day)) if day else 1
            text += " Without charging at home you would stop at a public charger about every %s in deep winter." % ("day" if trips == 1 else state.plural(trips, "day"))
        self.day_say.text = text
        t = carmath.CAA_TEST.get(self.name)
        self.tested.visible = bool(t) and not wltp
        if t:
            note = carmath.CAA_NOTE.get(self.name)
            self.tested.text = "This model was in CAA's test: %s driven against %s official, %d%% less%s." % (fmt.km(t[1]), fmt.km(t[0]), t[2], (" (%s)" % note) if note else "")

    @staticmethod
    def _ten(v):
        return int(round(v / 10.0)) * 10

    def _r(self, v):
        return fmt.km(self._ten(v)).rsplit(" ", 1)[0]

    def cold_click(self, event):
        state.store_set(COLD, str(event.currentTarget.getAttribute("data-c")))
        self.refresh()

    def home_click(self, event):
        state.store_set(HOME, str(event.currentTarget.getAttribute("data-h")))
        self.refresh()

    @handle("day_box", "change")
    def day_box_change(self, **event_args):
        v = prefs.number(self.day_box.text)
        if v and 0 < v < 3000:
            state.store_set(DAY, int(round(v / 0.621371)) if fmt.units() == "imperial" else v)

    @handle("day_box", "lost_focus")
    def day_box_lost_focus(self, **event_args):
        if prefs.number(self.day_box.text) is False:
            state.toast("The distance needs to be a number.", "error")
        self.refresh()

    @handle("day_box", "pressed_enter")
    def day_box_pressed_enter(self, **event_args):
        self.refresh()
