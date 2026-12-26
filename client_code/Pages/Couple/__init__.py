import random

import anvil.server
from anvil import *
from anvil.js import window

from ._anvil_designer import CoupleTemplate
from ... import lifetime, router, state


class Couple(CoupleTemplate):
    """#couple: start a round about your five; #couple/<token>: rate them. The second person needs only the link. Nobody sees the
    other's answers until both have finished (server: Couple.py)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.token = args[0] if args else ""
        self.v: dict = {}
        self._busy = False
        state.heading(self.title, 1)
        state.live(self.saved)
        self.cards_panel.add_event_handler("x-rated", self._rated)
        parts = (self.start_box, self.rate_box, self.wait_box, self.result_box, self.end_box, self.share_box, self.gone_box)
        for p in parts:
            p.visible = False
        if self.token:
            self._load()
        else:
            self._start_page()

    # ---- start
    def _start_page(self):
        self.title.text = "Two people, one car"
        self.lead.text = "You each rate the five apart, without seeing the other's answers. When both are done, you see where you agree."
        self.start_box.visible = True
        me = state.me()
        self.name_field.visible = bool(me)
        self.start_button.text = "Start with my five" if me else "Sign in to start"
        if me:
            self.name_box.text = str(me.get("name") or "").split(" ")[0] if "@" not in str(me.get("name") or "") else ""
            rounds = anvil.server.call("couple_mine")["rounds"]
            self.old_box.visible = bool(rounds)
            self.old_panel.items = rounds
        else:
            self.old_box.visible = False

    @handle("start_button", "click")
    def start_button_click(self, **event_args):
        if not state.me():
            router.remember_after("#couple")
            router.go("auth")
            return
        r = anvil.server.call("couple_start", self.name_box.text or "")
        if r.get("locked"):
            lifetime.offer("Another round of rating together")
        elif not r.get("ok"):
            state.toast(r.get("error"), "error")
        else:
            router.go("couple", r["token"])

    # ---- one round
    def _key(self):
        """This browser's own key for this link: without it nobody gets the typed answers back, not even with the link."""
        name = "couple." + self.token
        k = state.store_get(name)
        if not k:
            k = "".join(random.choice("abcdefghijkmnpqrstuvwxyz23456789") for _ in range(24))
            state.store_set(name, k)
        return k

    def _load(self):
        r = anvil.server.call("couple_get", self.token, self._key())
        if not r.get("ok"):
            self.title.text, self.lead.text = "This link has ended", "The person who made it closed it, or it was typed wrong. Ask them for a new one."
            self.gone_box.visible = True
            return
        self._draw(r)

    def _draw(self, v):
        self.v = v
        owner, other = v["owner"], v["b_name"] if v["side"] == "a" else v["a_name"]
        self.share_box.visible = owner and not v["other_done"]
        self.link_box.text = str(window.location.origin) + str(window.location.pathname) + router.href("couple", v["token"])
        state.set_control_attr(self.link_box, "aria-label", "Link for the other person")
        state.set_control_attr(self.link_box, "readonly", "readonly")
        self.end_box.visible = owner
        self.rate_box.visible = not v["my_done"]
        self.wait_box.visible = v["my_done"] and not v["both"]
        self.result_box.visible = v["both"]
        if v["both"]:
            self.title.text = "Where you agree"
            res = v["results"]
            top = next((x for x in res if not x["no"]), None)
            self.lead.text = ("The %s is the one neither of you rules out and that the less keen person likes best." % top["name"]) if top else \
                "Every car was ruled out by one of you. Good to know now: look at Explore together and pick new ones."
            self.result_panel.items = [dict(x, a_name=v["a_name"], b_name=v["b_name"], first=x is top) for x in res]
            self.a_key.text, self.b_key.text = v["a_name"], v["b_name"]
        elif v["my_done"]:
            self.title.text = "Your answers are in"
            self.lead.text = "%s isn't done yet. The results open for both of you at the same moment." % other
        else:
            self.title.text = "How much do you want each one?"
            self.lead.text = ("Rate all %d. Nobody sees your answers until you're both done, not even that you started." % len(v["cars"])) if owner else \
                "%s asks what you think of %s. You don't need an account. Your answers stay hidden until you're both done." % (v["a_name"], state.plural(len(v["cars"]), "car"))
            self.mine = {c["id"]: dict(v["mine"].get(c["id"]) or {}) for c in v["cars"]}
            self.cards_panel.items = [{"car": c, "mine": self.mine[c["id"]]} for c in v["cars"]]
            self.my_name_field.visible = not owner
            self.my_name.text = "" if v["b_name"] == "Your partner" else v["b_name"]
            self._count()

    def _count(self):
        n, all_ = len([1 for m in self.mine.values() if m.get("stars")]), len(self.mine)
        self.finish_button.text = "I'm done" if n == all_ else "Rate %d more to finish" % (all_ - n)
        self.finish_button.enabled = n == all_

    def _rated(self, **event_args):
        self._count()
        r = anvil.server.call_s("couple_rate", self.token, self.mine, self.my_name.text or "", False, self._key())
        self.saved.text = "Saved" if r.get("ok") else (r.get("error") or "Not saved")

    @handle("finish_button", "click")
    def finish_button_click(self, **event_args):
        if not confirm("After this your answers can't be changed: that keeps it fair.", title="Finish your side?", buttons=[("Not yet", False), ("I'm done", True)], role="app-dialog"):
            return
        r = state.call("couple_rate", self.token, self.mine, self.my_name.text or "", True, self._key())
        if r:
            self._draw(r)
            window.scrollTo(0, 0)

    @handle("look_button", "click")
    def look_button_click(self, **event_args):
        self._load()
        if self.v.get("my_done") and not self.v.get("both"):
            state.toast("Not yet. The other person still has to finish.")

    @handle("copy_button", "click")
    def copy_button_click(self, **event_args):
        state.copy(self.link_box.text or "", "Link copied. Send it to one person.")

    @handle("end_button", "click")
    def end_button_click(self, **event_args):
        if confirm("The link stops working and both people's answers are deleted.", title="End this round?", buttons=[("Cancel", False), ("End it", True)], role="app-dialog"):
            if state.call("couple_end", self.token) is not None:
                state.toast("Ended. The answers are deleted.", "ok")
                router.go("couple")
