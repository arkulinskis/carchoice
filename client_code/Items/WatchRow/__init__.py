from anvil import *

from ._anvil_designer import WatchRowTemplate
from ... import fmt, prefs, state


def seen_line(ad):
    """'Looked 4 days ago · down $900 since you saved it'"""
    w = ad.get("watch") or ad
    bits = ["Last looked %s" % state.ago(w["last"])] if w.get("last") else []
    ch = w.get("change") or 0
    if ch:
        bits.append("%s %s since you saved it" % ("down" if ch < 0 else "up", fmt.money(abs(ch), ad["currency"])))
    if w.get("gone"):
        bits.append("marked gone")
    elif w.get("came_back"):
        bits.append("it was gone and came back")
    return " · ".join(bits)


class WatchRow(WatchRowTemplate):
    """One saved ad to look at again: open it, then one tap says what you saw. item = a listing (list_listings) or a brief
    one (get_home). Raises x-checked with the fresh listing."""

    def __init__(self, **properties):
        super().__init__(**properties)
        self._draw()

    def _draw(self):
        it = self.item
        w = it.get("watch") or it
        self.title.text = it["title"]
        self.price.text = fmt.money(it["price"], it["currency"]) if it.get("price") else "No price"
        self.seen.text = seen_line(it)
        state.set_attr(self.open_link, "href", it["url"])
        state.set_attr(self.open_link, "aria-label", "Open the ad: %s" % it["title"])
        gone = bool(w.get("gone"))
        self.back_button.visible, self.gone_button.visible = gone, not gone
        self.same_button.visible = self.new_button.visible = not gone
        self.new_box.visible = False

    def _say(self, result, price=None):
        r = state.call("check_listing", self.item["id"], result, price)
        if r is None:
            return
        li = r["listing"]
        last = (li["watch"]["checks"] or [{}])[-1].get("result")
        state.toast({"same": "Noted: same price.", "lower": "It came down. Noted.", "higher": "It went up. Noted.",
                     "gone": "Noted: gone.", "back": "Noted: it's back."}.get(last or "", "Noted."), "ok")
        self.parent.raise_event("x-checked", listing=li)

    @handle("same_button", "click")
    def same_button_click(self, **event_args):
        self._say("same")

    @handle("gone_button", "click")
    def gone_button_click(self, **event_args):
        self._say("gone")

    @handle("back_button", "click")
    def back_button_click(self, **event_args):
        self._say("back")

    @handle("new_button", "click")
    def new_button_click(self, **event_args):
        self.new_box.visible = not self.new_box.visible
        if self.new_box.visible:
            state.set_control_attr(self.price_box, "inputmode", "numeric")
            state.focus(self.price_box)

    @handle("price_box", "pressed_enter")
    def price_box_pressed_enter(self, **event_args):
        self.save_button_click()

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        v = prefs.number(self.price_box.text)
        if not v:
            state.toast("Type the new price as a number.", "error")
            return
        self._say("lower", v)
