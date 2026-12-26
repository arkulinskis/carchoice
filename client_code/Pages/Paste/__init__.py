import json

import anvil.server
from anvil import *

from ._anvil_designer import PasteTemplate
from ... import catalog, fmt, prefs, router, state

DRAFT = "paste"
EXAMPLE = """2020 Mazda CX-5 GS AWD
Asking $21,900 CAD, 74,000 km
Private sale. I am out of town, so I need a deposit to hold the car until Friday.
First come, first served."""


class Paste(PasteTemplate):
    """#paste, "Check an ad": the address and text of an ad go in, and what they say comes out with the words it came from
    (server: AdReader.read_ad, which never opens the address). Unclear stays empty. Members save it and get the deal check;
    visitors keep the draft in this browser while they make an account."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        state.heading(self.title, 1)
        for lab in (self.found_title, self.signs_title, self.ask_title):
            state.heading(lab, 2)
        state.set_control_attr(self.url_box, "type", "url")
        state.set_control_attr(self.url_box, "inputmode", "url")
        self.r: dict = {}
        self.out.visible = False
        self.message.visible = False
        try:
            d = json.loads(state.store_get(DRAFT) or "{}")
        except Exception:
            d = {}
        if d.get("url") or d.get("text"):   # typed before signing in
            self.url_box.text, self.text_box.text = d.get("url") or "", d.get("text") or ""
            state.store_set(DRAFT, "")
            self._read()

    @handle("url_box", "pressed_enter")
    def url_box_pressed_enter(self, **event_args):
        self._read()

    @handle("read_button", "click")
    def read_button_click(self, **event_args):
        self._read()

    @handle("example_button", "click")
    def example_button_click(self, **event_args):
        self.url_box.text, self.text_box.text = "", EXAMPLE
        self._read()

    def _read(self):
        self.read_button.enabled = False
        try:
            r = anvil.server.call("read_ad", self.url_box.text or "", self.text_box.text or "")
        finally:
            self.read_button.enabled = True
        self.message.visible = not r.get("ok")
        self.out.visible = bool(r.get("ok"))
        self.wait.visible = not self.out.visible
        if not r.get("ok"):
            self.message.text = r.get("error") or "That didn't work."
            return
        self.r = r
        self._draw()

    def _val(self, k):
        return (self.r["fields"].get(k) or {}).get("value")

    def _draw(self):
        r, f = self.r, self.r["fields"]
        cur = self._val("currency") or prefs.get().get("currency") or "USD"
        car = r.get("car")
        models = r["models"]
        rows = [("Car", car["name"] if car else "", "car", "More than one car fits: %s." % ", ".join(m["name"] for m in models) if len(models) > 1 else "No model from the table is named. You can pick it when you save."),
                ("Year", str(self._val("year") or ""), "year", "No single model year is given."),
                ("Price", fmt.money(self._val("price"), cur) if self._val("price") else "", "price",
                 "Several amounts: %s. Which one is it?" % ", ".join(fmt.money(p, cur) for p in r["prices"]) if len(r["prices"]) > 1 else "No clear asking price."),
                ("Distance", fmt.km(self._val("km")) if self._val("km") else "", "km", "No odometer reading."),
                ("Seller", self._val("seller") or "", "seller", "It doesn't say who is selling.")]
        self.found_panel.items = [{"label": a, "value": v, "words": f[k]["words"] if v and k in f else empty, "from": f[k]["from"] if k in f else ""} for a, v, k, empty in rows]
        n = len([1 for x in rows if x[1]])
        self.found_title.text = "Read %d of 5" % n
        self.found_note.text = "Only the address was read, and nobody opened it. Paste the ad's text too and there is more to find." if not r["read_text"] else "Check it against the ad: what isn't clear is left empty on purpose."
        signs = r["signs"]
        self.signs_box.visible = r["read_text"]
        self.signs_title.text = "%s in the text" % state.plural(len(signs), "warning sign") if signs else "No warning signs in the text"
        self.no_signs.visible = not signs
        self.signs_panel.items = signs
        self.ask_panel.items = [{"left": str(i + 1), "right": q} for i, q in enumerate(r["questions"])]
        me = bool(state.me())
        self.save_button.text = "Save it and run the deal check" if me else "Create a free account to save it"
        self.save_note.text = "" if me else "What you pasted stays in this browser until then."
        self.save_note.visible = not me
        self.car_links.visible = bool(car)
        if car:
            state.set_attr(self.car_link, "href", router.href("car", car["id"]))
            state.set_attr(self.check_link, "href", router.href("inspect", "car", car["id"], self._val("year") or ""))
        self._price_line(car, cur)

    def _price_line(self, car, cur):
        """What the app's own ageing rule makes of the new price: a wide range, clearly labelled, never a market price."""
        import datetime
        from ... import carmath, cost
        year, price = self._val("year"), self._val("price")
        self.rough.visible = False
        if not (car and year and price):
            return
        s = (catalog.specs([car["id"]]) or [{"s": {}}])[0]["s"]
        age = datetime.date.today().year - year
        first = s.get("year_from")
        if not s.get("price") or age < 1 or age > 12 or (first and year < first):
            return
        lo, _, hi = carmath.aged_value(s["price"] * cost.CURRENCIES.get(cur, 1.0), age)
        self.rough.visible = True
        self.rough.text = ("Rough guide: aged by our rule, today's base price of a new one (%s) comes to %s to %s at %s old%s. The ad asks %s. Trim, condition and distance aren't in it: three ads of the same model tell you more."
                           % (fmt.money(s["price"]), fmt.money(round(lo, -2), cur), fmt.money(round(hi, -2), cur), state.plural(age, "year"),
                              "" if cur == "USD" else ", with a US dollar at about %s" % cost.CURRENCIES.get(cur), fmt.money(price, cur)))

    @handle("copy_button", "click")
    def copy_button_click(self, **event_args):
        state.copy("\n".join("- " + q for q in self.r["questions"]), "Questions copied.")

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        url, text = (self.url_box.text or "").strip(), self.text_box.text or ""
        if not state.me():
            state.store_set(DRAFT, json.dumps({"url": url, "text": text[:12000]}))
            router.remember_after("#paste")
            router.go("auth", "signup")
            return
        from ...Dialogs.AddListing import AddListing
        first = next((ln.strip() for ln in text.split("\n") if ln.strip()), "")
        pre = {"url": url, "title": first if 5 < len(first) <= 120 else "", "car_id": self._val("car"), "year": self._val("year"),
               "price": self._val("price"), "km": self._val("km"), "seller": self._val("seller") or "",
               "currency": self._val("currency") or prefs.get().get("currency") or "USD"}
        saved = alert(AddListing(prefill=pre), buttons=[], role="app-dialog", large=True)
        if not saved:
            return
        state.toast("Ad saved.", "ok")
        from ...Dialogs.DealCheck import DealCheck
        li = next((x for x in state.call("list_listings")["listings"] if x["id"] == saved["id"]), saved)
        alert(DealCheck(listing=li, flags=[s["key"] for s in self.r["signs"]]), buttons=[], role="app-dialog", large=True)
        router.go("listings", saved.get("car_id") or "")
