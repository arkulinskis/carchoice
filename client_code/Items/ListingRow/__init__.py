from anvil import *

from ._anvil_designer import ListingRowTemplate
from ... import fmt, router, state
from ..WatchRow import seen_line

VERDICT_ROLE = {"Good price": "badge-good", "Fair price": "badge-brand", "Pricey": "badge-warn", "Not enough data": "badge-plain"}


class ListingRow(ListingRowTemplate):
    """One saved listing on #listings. item = a listing from list_listings (+ "statuses"). Edit / Delete raise
    x-edit / x-deleted on the panel; the status saves itself."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        state.set_attr(self.title_link, "rel", "noopener")
        meta = [it["host"]] + [x for x in (it.get("car_name"), it.get("location"), it.get("seller")) if x]
        self.meta.text = " · ".join(meta)
        self.price.text = fmt.money(it["price"], it["currency"]) if it.get("price") else "No price"
        self.price.role = ["ls-amount"] if it.get("price") else ["ls-amount", "faint"]
        yk = [str(it["year"])] if it.get("year") else []
        if it.get("km") is not None:
            yk.append(fmt.km(it["km"]))
        self.yk.text = " · ".join(yk)
        sc = it.get("score")
        if sc:
            self.verdict.text = sc["verdict"]
            self.verdict.role = ["badge", VERDICT_ROLE.get(sc["verdict"], "badge-brand")]
            self.score_note.text = ("%d of %d for this model · fair ≈ %s" % (sc["rank"], sc["of"], fmt.money(sc["fair"], it["currency"]))) if sc["enough"] else \
                "%d of the %d ads a verdict needs" % (sc["of"], sc["need"])
        else:
            self.verdict.visible = False
            self.score_note.text = ("Add a price and year to compare" if not (it.get("price") and it.get("year"))
                                    else ("Pick the car to compare" if not it.get("car_id") else "Save two more ads of this model for a verdict"))
        self.too_good.visible = bool(sc and sc.get("ratio") and sc["ratio"] <= 0.75)
        self.behind_button.visible = bool(it.get("car_id") and it.get("price") and it.get("year"))
        self.seen.text = seen_line(it)
        gone = it["watch"]["gone"]
        self.gone_badge.visible = gone
        state.set_attr(self.inspect_link, "href", router.href("inspect", "listing", it["id"]))
        state.set_attr(self.offer_link, "href", router.href("sheet", it["id"]))
        for el, what in ((self.inspect_link, "Inspection checklist"), (self.offer_link, "Offer")):
            state.set_attr(el, "aria-label", "%s for %s" % (what, it["title"]))
        state.set_control_attr(self.behind_button, "aria-label", "The ads behind the price of %s" % it["title"])
        state.set_control_attr(self.watch_button, "aria-label", "Look again at %s" % it["title"])
        self._draw_deal()
        self.row.classes["is-out"] = it["status"] in ("Not for me",)
        self.row.classes["is-bought"] = it["status"] == "Bought"
        self.status_dd.items = it.get("statuses") or [it["status"]]
        self.status_dd.selected_value = it["status"]
        state.set_control_attr(self.status_dd, "aria-label", "Status of %s" % it["title"])
        state.set_control_attr(self.edit_button, "aria-label", "Edit %s" % it["title"])
        state.set_control_attr(self.delete_button, "aria-label", "Delete %s" % it["title"])

    def _draw_deal(self):
        d = self.item.get("deal")
        self.deal_line.visible = bool(d)
        self.deal_button.text = "Deal check" if not d else "Edit deal"
        state.set_control_attr(self.deal_button, "aria-label", "Deal check for %s" % self.item["title"])
        if not d:
            return
        keys = ["agreed", "doc_fee", "addons", "market_adj", "taxes", "other"]
        otd = sum((d.get(k) or 0) for k in keys) - (d.get("trade_in") or 0)
        bits = ["Out the door %s" % fmt.money(round(otd), self.item["currency"])] if otd > 0 else []
        padding = (d.get("addons") or 0) + (d.get("market_adj") or 0)
        if padding:
            bits.append("%s add-ons/markup" % fmt.money(round(padding), self.item["currency"]))
        n = len(d.get("flags") or [])
        if n:
            bits.append(state.plural(n, "red flag"))
        self.deal_line.text = " · ".join(bits) or "Deal check saved"
        self.deal_line.role = ["fine-print", "ls-deal", "is-bad"] if n else ["fine-print", "ls-deal"]

    @handle("deal_button", "click")
    def deal_button_click(self, **event_args):
        from ...Dialogs.DealCheck import DealCheck
        r = alert(DealCheck(listing=self.item), buttons=[], role="app-dialog", large=True)
        if r is None:
            return
        self.item["deal"] = None if r == "cleared" else r
        self._draw_deal()
        state.toast("Deal check cleared." if r == "cleared" else "Deal check saved.", "ok")

    @handle("behind_button", "click")
    def behind_button_click(self, **event_args):
        self.parent.raise_event("x-behind", item=self.item)

    @handle("watch_button", "click")
    def watch_button_click(self, **event_args):
        self.parent.raise_event("x-watch", item=self.item)

    @handle("status_dd", "change")
    def status_dd_change(self, **event_args):
        if state.call("set_listing_status", self.item["id"], self.status_dd.selected_value) is not None:
            self.item["status"] = self.status_dd.selected_value
            self.row.classes["is-out"] = self.item["status"] == "Not for me"
            self.row.classes["is-bought"] = self.item["status"] == "Bought"
            state.toast("Marked: %s" % self.item["status"], "ok")
            self.parent.raise_event("x-status")

    @handle("edit_button", "click")
    def edit_button_click(self, **event_args):
        self.parent.raise_event("x-edit", item=self.item)

    @handle("delete_button", "click")
    def delete_button_click(self, **event_args):
        if confirm("The link and your notes on it are deleted.", title="Delete this listing?",
                   buttons=[("Cancel", False), ("Delete", True)], role="app-dialog"):
            if state.call("delete_listing", self.item["id"]) is not None:
                self.parent.raise_event("x-deleted")
