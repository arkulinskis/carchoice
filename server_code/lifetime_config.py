"""What lifetime access means in THIS app (Lifetime.py is the same in every app; this file is the app's own).

    APP_NAME   shown on the offer and on the Stripe receipt
    FREE       what everyone gets (shown on the offer, so people see what they keep)
    PAID       what the one-time price unlocks (shown on the offer); keep each line short
    PRICE      the one-time price in US dollars
    CAPS       fair-use limits for lifetime buyers per month, e.g. {"scans": 20} (check with Lifetime.within_cap)
    FREE_CAPS  the same limits for free users, e.g. {"scans": 3}
Written by tools/lifetime_rollout.py from APP_MAKER/money/lifetime/plan.json; edit freely afterwards.
"""
APP_NAME = "CarChoice"
FREE = [
    "All 268 models, 44 filters, your five and compare",
    "Price checks with every ad behind them, deal check, scam signs",
    "Recalls, complaints and the inspection-day checklist",
    "Five-year costs, winter score, electric range in winter",
    "One negotiation sheet and one round of rating together",
]
PAID = [
    "A negotiation sheet for every ad: opening offer, reasons, walk-away price",
    "Print each one as a page to take with you",
    "Rate your five together as often as you like",
    "For all the cars you look at, not per report",
]
PRICE = 9
CAPS = {}
FREE_CAPS = {}
