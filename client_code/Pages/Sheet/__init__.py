from anvil import *
from anvil.js import window

from ._anvil_designer import SheetTemplate
from ... import fmt, lifetime, prefs, router, state


class Sheet(SheetTemplate):
    """#sheet/<listing id>: the negotiation sheet of one ad. Opening offer, walk-away price and how each is worked out, reasons that
    come from the member's own ads and inspection, a polite message, and a page to print. Server: Buying.get_sheet / save_sheet."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.lid = args[0] if args else ""
        state.heading(self.title, 1)
        for box in (self.room_box, self.budget_box, self.repairs_box):
            state.set_control_attr(box, "inputmode", "numeric")
        state.set_control_attr(self.msg_box, "aria-label", "Message to the seller")
        r = state.call("get_sheet", self.lid) if self.lid else None
        self._show(r)

    def _show(self, r):
        r = r or {"none": True}
        self.sheet_box.visible = bool(r.get("sheet"))
        self.gate_box.visible = not r.get("sheet")
        self.msg_wrap.visible = bool(r.get("sheet"))
        if r.get("sheet"):
            self._draw(r["sheet"])
            return
        name = r.get("title") or "this ad"
        self.free_button.visible = bool(r.get("offer_free"))
        self.buy_button.visible = bool(r.get("locked"))
        state.set_attr(self.back_link, "href", "#listings")
        if r.get("offer_free"):
            self.gate_title.text = "Your free negotiation sheet"
            self.gate_text.text = "One sheet is free, for the ad you choose. Use it for \"%s\"? You can change the numbers as often as you like. Sheets for more ads are part of the buying kit." % name
        elif r.get("locked"):
            self.gate_title.text = "This is your second sheet"
            self.gate_text.text = "Your free one is on another ad. The buying kit, one payment, opens a sheet for \"%s\" and every other ad you save. The price check, the ads behind it, the recalls and the checklist stay free." % name
        elif r.get("need_price"):
            self.gate_title.text = "What does it cost?"
            self.gate_text.text = "\"%s\" has no asking price yet. Add it on Listings (Edit), then come back." % name
        else:
            self.gate_title.text = "Pick an ad to negotiate"
            self.gate_text.text = "Open Listings and choose Make an offer next to the ad."
        state.heading(self.gate_title, 2)

    def _draw(self, s):
        self.s = s
        li, plan = s["listing"], s["plan"]
        cur = li["currency"]
        money = lambda v: fmt.money(int(round(v)), cur)  # noqa: E731
        self.title.text = "Your offer for the %s" % (li["car_name"] or "car")
        self.facts.text = " · ".join(x for x in [li["title"], str(li["year"] or ""), fmt.km(li["km"]), li["host"], "asks " + money(li["price"])] if x)
        self.open_n.text, self.walk_n.text = money(plan["open"]), money(plan["walk"])
        self.walk_say.text = "The most this car is worth to you today" + (", held down by your own budget." if plan["capped"] else ". Above it, say thank you and leave.")
        same = plan["open"] >= plan["walk"]
        self.open_say.text = "Say this number first, then wait." if not same else "There is no room under your limit: open with it and hold."
        self.steps_panel.items = [{"left": t, "right": ("-" if v < 0 else "") + money(abs(v)), "strong": i >= len(plan["steps"]) - 2} for i, (t, v) in enumerate(plan["steps"])]
        self.fair_note.text = ("The fair estimate comes from %d of your ads." % s["of"]) if s["fair"] else "Not enough data for a fair estimate (it needs %d ads of this model), so this sheet starts from the asking price." % s["need"]
        self.room_box.text, self.budget_box.text = str(s["room"]), str(int(s["budget"])) if s["budget"] else ""
        self.repairs_box.text = str(int(s["repairs"])) if s["repairs"] else ""
        self.extra_box.text = s["extra"]
        self.fees_note.text = ("Tax and fees from your deal check: %s, taken off your budget." % money(s["fees"])) if s["fees"] else "No tax or fees typed yet: the deal check has a line for each."
        stops = [p for p in s["problems"] if p["stop"]]
        self.stop_box.visible = bool(stops)
        self.stop_box.text = "Before any offer: you marked %s. Settle that first, or walk away." % " and ".join(p["title"] for p in stops)
        why = list(s["reasons"]) + [x.strip() for x in s["extra"].split("\n") if x.strip()]
        self.why_panel.items = [{"left": str(i + 1), "right": w} for i, w in enumerate(why)]
        self.no_why.visible = not why
        self.not_inspected.visible = not s["inspection"]
        state.set_attr(self.inspect_link, "href", router.href("inspect", "listing", li["id"]))
        self.msg_box.text = self._message(s, why, money)

    @staticmethod
    def _message(s, why, money):
        li, plan = s["listing"], s["plan"]
        lines = ["Hello, thank you for your time with the %s." % (li["car_name"] or "car")]
        if why:
            lines.append("What I based my offer on:")
            lines += ["- " + w for w in why[:4]]
        lines.append("I can offer %s. If that works for you, I'd like a mechanic to look at it, and then we can sign and pay at the bank or the registry office." % money(plan["open"]))
        lines.append("If not, no hard feelings: let me know what you had in mind.")
        return "\n".join(lines)

    def _save(self):
        vals = {"extra": self.extra_box.text or ""}
        for k, box, name in (("room", self.room_box, "The room to open with"), ("budget", self.budget_box, "Your most"), ("repairs", self.repairs_box, "Repairs")):
            v = prefs.number(box.text)
            if v is False:
                state.toast("%s needs to be a number." % name, "error")
                return
            vals[k] = v
        r = state.call("save_sheet", self.lid, vals)
        if r:
            self._show(r)
            state.toast("Worked out again.", "ok")

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        self._save()

    @handle("free_button", "click")
    def free_button_click(self, **event_args):
        r = state.call("save_sheet", self.lid, {"room": 5})
        if r:
            self._show(r)

    @handle("buy_button", "click")
    def buy_button_click(self, **event_args):
        lifetime.offer("A sheet for every ad")

    @handle("copy_button", "click")
    def copy_button_click(self, **event_args):
        if not state.copy(self.msg_box.text or "", "Message copied."):
            state.focus(self.msg_box)

    @handle("print_button", "click")
    def print_button_click(self, **event_args):
        window.print()
