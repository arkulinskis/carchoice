import json

import anvil.js
import anvil.server
from anvil import *
from anvil.js import window

from ._anvil_designer import HomeTemplate
from ... import catalog, checklist, fmt, picks, router, state

STEPS = [("pick", "Pick your five"), ("find", "Save ads"), ("check", "Check the price"), ("inspect", "Inspect"), ("offer", "Make an offer")]
AT = {"pick": 0, "one_more": 0, "find": 1, "more_ads": 2, "inspect": 3, "offer": 4, "agree": 4, "bought": 5}


class Home(HomeTemplate):
    """#home, the page after sign-in: one next step for this buyer (server: Buying.get_home), how far they are, the ads worth
    looking at again and their five drawn to size."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self._stage = None
        self._go = {"a": "#explore", "b": "#paste"}
        state.heading(self.title, 1)
        self.due_panel.add_event_handler("x-checked", self._checked)
        self._load()

    def _load(self):
        r = anvil.server.call("get_home")
        self.r = r
        picks.set_from(r)
        self._draw_step(r)
        at = AT[r["step"]]
        done = r["done"]
        self.steps_panel.items = [{"n": i + 1, "label": label, "done": bool(done[k]) and i != at or r["step"] == "bought", "now": i == at}
                                  for i, (k, label) in enumerate(STEPS)]
        self._draw_due(r["due"])
        c = r["couple"]
        self.couple_line.text = "Two people choosing? Rate the five apart, then see where you agree." if not c else (
            "Both of you are done: see where you agree." if c["a_done"] and c["b_done"] else
            ("Your ratings are in. Waiting for the other person." if c["a_done"] else "You started rating together. Finish your side."))
        state.set_attr(self.couple_link, "href", router.href("couple", c["token"]) if c else "#couple")
        self.five_box.visible = bool(r["picks"])
        self.five_title.text = "Your five, to size" if len(r["picks"]) == r["max"] else "Your %s, to size" % ("first car" if len(r["picks"]) == 1 else "%d so far" % len(r["picks"]))
        state.heading(self.five_title, 2)

    def _draw_step(self, r):
        s, f = r["step"], r["focus"] or {}
        car = f.get("car_name") or "car"
        title = f.get("title") or ""
        a = ("Open Explore", "#explore")
        b = ("Check an ad you found", "#paste")
        fid = f.get("id")
        if s == "pick":
            h, p = "Start with the cars that could be yours", "Set a few filters and star up to five. Or paste an ad you already found."
        elif s == "one_more":
            h, p = "One car picked. Give it some company", "Star a second one and Compare shows them side by side."
        elif s == "find":
            h, p = "Now find them for sale", "Paste an ad you found: CarChoice reads the car, the price and the warning signs in it."
            a, b = ("Check an ad", "#paste"), ("Open the marketplace searches", "#picks")
        elif s == "more_ads":
            gaps = [n for n, bad in (("the car", not f.get("car_id")), ("the price", not f.get("price")), ("the year", not f.get("year"))) if bad]
            if gaps:
                h, p = "One ad is missing something", "Add %s to \"%s\" and it can be compared." % (" and ".join(gaps), title)
                a, b = ("Complete the ad", router.href("listings", f.get("car_id") or "-")), ("Check another ad", "#paste")
            else:
                left = max(1, r["need"] - r["same"])
                h = "%s of the %s to go" % ("One more ad" if left == 1 else "%d more ads" % left, car)
                p = "With %d ads of the same model CarChoice can say which one is priced well. You have %d." % (r["need"], r["same"])
                a, b = ("Add another ad", "#paste"), ("Inspect this one anyway", router.href("inspect", "listing", fid))
        elif s == "inspect":
            sc = f["score"]
            h = "Go and see the %s" % car
            p = "%s asks %s. %s among your %d ads. Open the checklist before you leave: it works without a signal." % (title, fmt.money(f["price"], f["currency"]), sc["verdict"], sc["of"])
            a, b = ("Open the checklist", router.href("inspect", "listing", fid)), ("The ads behind the price", "compare")
        elif s == "offer":
            i = f["inspected"]
            stop = i["stoppers"]
            h = "Sort out the papers first" if stop else "Make your offer on the %s" % car
            p = ("You marked a problem with: %s. That is a reason to stop, not a reason for a discount." % "; ".join(checklist.TITLES[k] for k in stop)) if stop else \
                "%d fine, %s on your list. The sheet turns that into an opening offer and a price to walk away at." % (i["ok"], state.plural(i["bad"], "problem"))
            a, b = ("Write the offer", router.href("sheet", fid)), ("Back to the checklist", router.href("inspect", "listing", fid))
            if stop:
                a, b = b, a
        elif s == "agree":
            h, p = "Agree, or walk away", "Your sheet for \"%s\" is ready. Keep the walk-away price in sight when you call." % title
            a, b = ("Open the sheet", router.href("sheet", fid)), ("I bought it", "bought")
        else:
            h, p = "You bought the %s" % car, "Enjoy it. Check its open recalls once by VIN, and see what the coming years cost."
            a, b = ("What it costs to keep", "#cost"), ("Its recalls and winter score", router.href("car", f["car_id"]) if f.get("car_id") else "#explore")
        self.title.text, self.say.text = h, p
        self.a_button.text, self._go["a"] = a
        self.b_button.text, self._go["b"] = b

    def _draw_due(self, due):
        self.due_panel.items = due
        self.due_box.visible = bool(due)

    def _checked(self, listing, **event_args):
        self._draw_due([d for d in self.due_panel.items if d["id"] != listing["id"]])

    def _open(self, target):
        fid = (self.r["focus"] or {}).get("id")
        if target == "compare":
            from ...Dialogs.Comparables import Comparables
            if alert(Comparables(listing_id=fid), buttons=[], role="app-dialog", large=True) == "add":
                router.go("paste")
        elif target == "bought":
            if state.call("set_listing_status", fid, "Bought") is not None:
                state.toast("Congratulations!", "ok")
                self._load()
        else:
            window.location.hash = target

    @handle("a_button", "click")
    def a_button_click(self, **event_args):
        self._open(self._go["a"])

    @handle("b_button", "click")
    def b_button_click(self, **event_args):
        self._open(self._go["b"])

    @handle("", "show")
    def form_show(self, **event_args):
        window.setTimeout(anvil.js.report_exceptions(self._drawings), 60)

    def _drawings(self):
        """The five to size, and the one this step is about in 3D: shapes drawn from length, height and clearance."""
        cc = getattr(window, "CC", None)
        if self._stage is not None or not cc or not getattr(cc, "silhouettes", None):
            return
        focus = (self.r["focus"] or {}).get("car_id")
        ids = [p["id"] for p in self.r["picks"]]
        shapes = [s for s in (catalog.shape(c) for c in catalog.specs(([focus] if focus else []) + ids)) if s]
        five = [dict(s, href=router.href("car", s["id"])) for s in shapes[1 if focus else 0:]]
        cc.silhouettes(self.dom_nodes["five"], json.dumps({"cars": five, "imperial": fmt.units() == "imperial"}))
        lead = shapes[0] if shapes else {"l": 4650, "h": 1600, "g": 175, "w": 1850, "body": "", "drive": "", "name": ""}
        self.shape_note.text = "%s: drawn from its real length, height and clearance. Not a picture of the car." % lead["name"] if lead["name"] else "A car without a name yet."
        self._stage = cc.carStage(self.dom_nodes["stage"], json.dumps(lead))

    @handle("", "hide")
    def form_hide(self, **event_args):
        if self._stage is not None:
            self._stage.destroy()
            self._stage = None
