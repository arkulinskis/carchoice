from anvil import *
from anvil.js import window

from ._anvil_designer import DealCheckTemplate
from ... import fmt, state

FLAGS = ["deposit", "no_meet", "title", "vin", "rush", "payment", "no_inspect", "history"]
FLAG_TEXT = {
    "deposit": "Never send a deposit for a car you haven't seen: it's the most common marketplace scam.",
    "no_meet": "A seller who won't call or meet is often not the owner, or there is no car.",
    "title": "Only buy from the person named on the title, and never with a loan still on it.",
    "vin": "A VIN that doesn't match can mean a stolen or rebuilt car: walk away.",
    "rush": "\"Other buyers\" pressure is a classic tactic. A good deal survives a night's sleep.",
    "payment": "Gift cards, crypto, wires and payment apps can't be clawed back: pay at a bank or the registry office.",
    "no_inspect": "No inspection, no deal: a mechanic's check costs far less than a hidden fault.",
    "history": "Salvage, flood or a title moved between states can mean title washing: get a full history report.",
}
MONEY = [("agreed", "agreed_box"), ("doc_fee", "doc_box"), ("addons", "addons_box"), ("market_adj", "market_box"),
         ("taxes", "taxes_box"), ("other", "other_box"), ("trade_in", "trade_box")]
DOC_FEE_HIGH = {"USD": 500, "CAD": 500, "EUR": 350, "GBP": 300, "AUD": 600}


def _n(v):
    try:
        f = float(v) if v not in (None, "") else 0.0
    except (TypeError, ValueError):
        return 0.0
    return f if f > 0 else 0.0


def _round_down(v, step=100):
    return int(v // step * step)


class DealCheck(DealCheckTemplate):
    """Deal check for one saved listing: the out-the-door total line by line, what's padding it (add-ons, market
    adjustment, a high doc fee), how it compares with the price check's fair estimate, a red-flag checklist for scams,
    and a ready-to-send message to the seller. listing = an item from list_listings. Closes with the saved deal
    (a dict), "cleared", or None."""

    def __init__(self, listing, **properties):
        super().__init__(**properties)
        self.li = listing
        self.cur = listing.get("currency") or "USD"
        d = listing.get("deal") or {}
        self.which.text = " · ".join(x for x in [listing.get("title"), fmt.money(listing["price"], self.cur) if listing.get("price") else "", listing.get("car_name")] if x)
        seller = str(listing.get("seller") or "").lower()
        self.seller = d.get("seller") or ("private" if "private" in seller or "owner" in seller else "dealer")
        boxes = {"agreed_box": self.agreed_box, "doc_box": self.doc_box, "addons_box": self.addons_box,
                 "market_box": self.market_box, "taxes_box": self.taxes_box, "other_box": self.other_box,
                 "trade_box": self.trade_box}
        self.boxes = {k: boxes[b] for k, b in MONEY}
        for k, box in self.boxes.items():
            v = d.get(k)
            if k == "agreed" and v is None:
                v = listing.get("price")
            box.text = v if v else None
            box.placeholder = "0"
            box.add_event_handler("change", self._changed)
        self.what_box.text = d.get("addons_what") or ""
        self.flags = {"deposit": self.f_deposit, "no_meet": self.f_no_meet, "title": self.f_title, "vin": self.f_vin,
                      "rush": self.f_rush, "payment": self.f_payment, "no_inspect": self.f_no_inspect,
                      "history": self.f_history}
        for k, cb in self.flags.items():
            cb.checked = k in (d.get("flags") or [])
            cb.add_event_handler("change", self._changed)
        self.clear_button.visible = bool(d)
        state.set_control_attr(self.msg_box, "aria-label", "Message to the seller")
        state.live(self.otd)
        self._draw_seller()
        self._draw()
        self.msg_box.text = self._message()

    # ------------------------------------------------------------------ reading and working it out
    def _vals(self):
        v = {k: _n(box.text) for k, box in self.boxes.items()}
        if self.seller == "private":
            v["doc_fee"] = v["addons"] = v["market_adj"] = 0.0
        return v

    def _fair(self):
        sc = self.li.get("score") or {}
        return sc.get("fair"), sc.get("of") or 0, sc.get("ratio")

    def _otd(self, v):
        return v["agreed"] + v["doc_fee"] + v["addons"] + v["market_adj"] + v["taxes"] + v["other"] - v["trade_in"]

    def _draw_seller(self):
        dealer = self.seller == "dealer"
        self.dealer_on.classes["on"] = dealer
        self.private_on.classes["on"] = not dealer
        for f in (self.doc_field, self.addons_field, self.market_field, self.what_field):
            f.visible = dealer
        self.dom_nodes["lines_h"].textContent = "The out-the-door price" if dealer else "What you'll pay in all"
        self.dom_nodes["lines_help"].textContent = ("Type every line of the written quote. Ask for it in writing before you visit."
                                                    if dealer else "The price you agreed, plus the tax and registration you pay when you transfer it.")

    def _draw(self):
        v = self._vals()
        money = lambda x: fmt.money(round(x), self.cur)  # noqa: E731
        otd = self._otd(v)
        self.otd.text = money(otd) if otd > 0 else "–"
        fair, of, ratio = self._fair()
        asking = self.li.get("price") or 0
        good, warn = [], []
        if fair and v["agreed"]:
            gap = v["agreed"] - fair
            if gap > fair * 0.03:
                warn.append("The car price is %s above your fair estimate (%s, from %d listings of this model)." % (money(gap), money(fair), of))
            elif gap < -fair * 0.03:
                good.append("The car price is %s under your fair estimate (%s)." % (money(-gap), money(fair)))
            else:
                good.append("The car price is close to your fair estimate (%s)." % money(fair))
            self.vs_fair.text = "fair car price ≈ %s, from %d of your listings" % (money(fair), of)
        else:
            self.vs_fair.text = "Save two or more listings of this model with price and year to get a fair estimate."
        if asking and v["agreed"] and v["agreed"] < asking:
            good.append("%s off the asking price." % money(asking - v["agreed"]))
        if v["market_adj"]:
            warn.append("Market adjustment %s: that's pure dealer markup. Ask for it to come off, or go to another dealer." % money(v["market_adj"]))
        if v["addons"]:
            share = 100.0 * v["addons"] / v["agreed"] if v["agreed"] else 0
            warn.append("Add-ons %s%s. They're almost always optional: ask for the quote without them, in writing."
                        % (money(v["addons"]), (" (%d%% of the car price)" % round(share)) if share >= 1 else ""))
        if v["doc_fee"] > DOC_FEE_HIGH.get(self.cur, 500):
            warn.append("A %s doc fee is high. Some places cap it; if not, ask for the car price to drop by the difference." % money(v["doc_fee"]))
        if ratio and ratio <= 0.75:
            warn.append("Too good to be true? This listing is %d%% under the others for the same model. Cheap listings are the usual bait for deposit scams." % round((1 - ratio) * 100))
        for k in FLAGS:
            if self.flags[k].checked:
                warn.append(FLAG_TEXT[k])
        self.good.text = "\n".join(good)
        self.good.visible = bool(good)
        self.warn.text = "\n".join(warn)
        self.warn.visible = bool(warn)

    def _message(self):
        v = self._vals()
        fair, of, _ = self._fair()
        title = self.li.get("title") if self.li.get("title") and self.li.get("title") != self.li.get("host") else ""
        title = title or self.li.get("car_name") or "car you listed"
        asking = self.li.get("price") or v["agreed"]
        base = min(x for x in (asking, fair) if x) if (asking or fair) else 0
        if not fair and base:
            base = base * 0.95
        offer = _round_down(base) if base else 0
        money = lambda x: fmt.money(x, self.cur)  # noqa: E731
        if self.seller == "private":
            lines = ["Hi, is the %s still available?" % title]
            if fair and of >= 2:
                lines.append("I've been comparing %d similar listings and they work out around %s for this year and mileage." % (of, money(fair)))
            if offer:
                lines.append("Would you take %s?" % money(offer))
            lines.append("I'd like to see it in person with the title in your name, have a mechanic look at it, and pay at the bank or registry office when we sign.")
            return " ".join(lines)
        target = offer + v["doc_fee"] + v["taxes"] + v["other"] - v["trade_in"] if offer else 0
        lines = ["Hi, I'm interested in the %s." % title]
        if fair and of >= 2:
            lines.append("Comparing %d listings of the same model, a fair price for this one is about %s." % (of, money(fair)))
        if target > 0:
            extra = []
            if v["addons"]:
                extra.append("add-ons")
            if v["market_adj"]:
                extra.append("market adjustment")
            lines.append("I can do %s out the door, including all taxes and fees%s." % (money(_round_down(target)), (", without the " + " or ".join(extra)) if extra else ""))
        lines.append("If that works, please send me a written out-the-door quote and I'll come in.")
        return " ".join(lines)

    # ------------------------------------------------------------------ events
    def _changed(self, **event_args):
        self._draw()

    def seller_click(self, event):
        self.seller = str(event.currentTarget.getAttribute("data-s"))
        self._draw_seller()
        self._draw()
        self.msg_box.text = self._message()

    @handle("redo_button", "click")
    def redo_button_click(self, **event_args):
        self.msg_box.text = self._message()

    @handle("copy_button", "click")
    def copy_button_click(self, **event_args):
        text = self.msg_box.text or ""
        try:
            window.navigator.clipboard.writeText(text)
            state.toast("Message copied.", "ok")
        except Exception:
            state.focus(self.msg_box)
            state.toast("Select the message and copy it.")

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        v = self._vals()
        data = {k: (v[k] or None) for k in self.boxes}
        data.update(seller=self.seller, addons_what=self.what_box.text or "",
                    flags=[k for k in FLAGS if self.flags[k].checked])
        r = state.call("save_deal", self.li["id"], data)
        if r is not None:
            self.raise_event("x-close-alert", value=r["deal"])

    @handle("clear_button", "click")
    def clear_button_click(self, **event_args):
        if state.call("save_deal", self.li["id"], None) is not None:
            self.raise_event("x-close-alert", value="cleared")

    @handle("cancel_button", "click")
    def cancel_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=None)
