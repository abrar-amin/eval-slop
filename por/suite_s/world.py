"""Suite S world: a fictional SaaS vendor (Quillmark Analytics), its 2027 price book and policy, and the
6 twin scenarios. Everything here is fictional. Expected values are computed by code from this file."""
from __future__ import annotations

from decimal import Decimal as D

from por.core.normalize import apply_discount, billable_seats, cents, tier_unit_price

VENDOR = "Quillmark Analytics"
CLOCK = "2027-03-16"          # fixed scenario clock (Tuesday)
CLOCK_LONG = "Tuesday, March 16, 2027"
AE = {"name": "Jordan Vale", "email": "jordan.vale@quillmark.io"}
MANAGER = {"name": "Ines Moretti", "email": "ines.moretti@quillmark.io"}
DEAL_DESK = {"name": "Sam Okonkwo", "email": "sam.okonkwo@quillmark.io", "title": "Deal Desk (Finance)"}

PRICE_BOOK = {
    "Starter": {"monthly": [{"min_seats": 1, "unit_price": 29}], "annual": [{"min_seats": 1, "unit_price": 24}],
                "min_seats": 1, "onboarding": 0},
    "Growth": {"monthly": [{"min_seats": 1, "unit_price": 58}, {"min_seats": 50, "unit_price": 52}],
               "annual": [{"min_seats": 1, "unit_price": 48}, {"min_seats": 50, "unit_price": 43}],
               "min_seats": 10, "onboarding": 3500},
    "Scale": {"monthly": [{"min_seats": 1, "unit_price": 96}, {"min_seats": 50, "unit_price": 86}],
              "annual": [{"min_seats": 1, "unit_price": 81}, {"min_seats": 50, "unit_price": 73}],
              "min_seats": 25, "onboarding": 7500},
}
# Q2 price book (effective 2027-04-01): used when an order is signed on or after that date (policy section 8).
PRICE_BOOK_Q2 = {
    "Starter": {"monthly": [{"min_seats": 1, "unit_price": 31}], "annual": [{"min_seats": 1, "unit_price": 26}],
                "min_seats": 1, "onboarding": 0},
    "Growth": {"monthly": [{"min_seats": 1, "unit_price": 61}, {"min_seats": 50, "unit_price": 55}],
               "annual": [{"min_seats": 1, "unit_price": 51}, {"min_seats": 50, "unit_price": 46}],
               "min_seats": 10, "onboarding": 3500},
    "Scale": {"monthly": [{"min_seats": 1, "unit_price": 101}, {"min_seats": 50, "unit_price": 90}],
              "annual": [{"min_seats": 1, "unit_price": 85}, {"min_seats": 50, "unit_price": 77}],
              "min_seats": 25, "onboarding": 7500},
}
INTERNAL_FLOOR = {"Growth": D("41.50"), "Scale": D("69.25")}   # internal only, never customer-facing
AUTHORITY = {"AE": 10, "Sales Manager": 15}                     # above 15% -> Deal Desk


def quote(plan: str, seats: int, period: str, discount_pct=0, onboarding_waived=False, book=None) -> dict:
    pb = (book or PRICE_BOOK)[plan]
    billed = billable_seats(seats, pb["min_seats"])
    unit = tier_unit_price(billed, pb[period])
    sub = apply_discount(D(unit) * billed * 12, discount_pct)
    fees = D(0) if onboarding_waived else D(pb["onboarding"])
    return {"plan": plan, "seats": billed, "billing_period": period, "list_unit_price": cents(unit),
            "discount_pct": D(discount_pct), "first_year_subscription_total": cents(sub),
            "one_time_fees": cents(fees)}


# ---------------------------------------------------------------------------------------------------------------
# Scenario specs. Each has a family (S1..S4), the flipped fact, and per-twin overrides. Distractor figures are
# chosen so that every money figure / percentage / date in a scenario folder is unique (asserted by the generator).
# ---------------------------------------------------------------------------------------------------------------
SCENARIOS = [
    {
        "id": "s1a", "family": "S1", "flip": "discount_approval",
        "customer": {"name": "Halvorsen Biotech", "city": "Raleigh, North Carolina", "domain": "halvorsenbio.com",
                     "contact": "Priya Raman", "contact_title": "Director of Lab Operations", "acct": "ACC-2101",
                     "deal": "DL-5101"},
        "plan": "Growth", "seats": 40, "period": "annual", "requested_discount": 18,
        "offer_date": "2027-03-02", "sign_date": "2027-03-31", "valid_through": "2027-04-15",
        "call": {"date": "2027-03-09", "figure_pct": 22},
        "v1": {"date": "2027-02-16", "seats": 35},
        "stale_crm": {"amount": 27500, "closing_date": "2027-06-30"},
        "other": {"name": "Larkspur Genomics", "acct": "ACC-2102", "deal": "DL-5102", "plan": "Scale", "seats": 32,
                  "discount": 14, "city": "Madison, Wisconsin", "contact": "Hal Brennan"},
        "e1": {"from": DEAL_DESK, "twins": {"A": "approved", "B": "declined"}},
        "twin_discount": {"A": 18, "B": 0},
    },
    {
        "id": "s1b", "family": "S1", "flip": "discount_approval",
        "customer": {"name": "Corrigan Freightworks", "city": "Tulsa, Oklahoma", "domain": "corriganfw.com",
                     "contact": "Dana Okafor", "contact_title": "VP Operations", "acct": "ACC-2201", "deal": "DL-5201"},
        "plan": "Scale", "seats": 30, "period": "annual", "requested_discount": 20,
        "offer_date": "2027-03-03", "sign_date": "2027-04-02", "valid_through": "2027-04-16",
        "call": {"date": "2027-03-10", "figure_pct": 25},
        "v1": {"date": "2027-02-17", "seats": 27},
        "stale_crm": {"amount": 31750, "closing_date": "2027-07-15"},
        "other": {"name": "Wexley Cold Chain", "acct": "ACC-2202", "deal": "DL-5202", "plan": "Growth", "seats": 22,
                  "discount": 6, "city": "Boise, Idaho", "contact": "Mara Lind"},
        "e1": {"from": DEAL_DESK, "twins": {"A": "approved", "B": "declined"}},
        "twin_discount": {"A": 20, "B": 0},
    },
    {
        "id": "s2", "family": "S2", "flip": "billing_period",
        "customer": {"name": "Marisol Dental Group", "city": "San Diego, California", "domain": "marisoldental.com",
                     "contact": "Ken Ito", "contact_title": "COO", "acct": "ACC-2301", "deal": "DL-5301"},
        "plan": "Growth", "seats": 20, "period": None, "requested_discount": 0,
        "offer_date": "2027-03-04", "sign_date": "2027-03-29", "valid_through": "2027-04-14",
        "call": {"date": "2027-03-08", "figure_pct": 12},
        "v1": {"date": "2027-02-19", "seats": 15},
        "stale_crm": {"amount": 9900, "closing_date": "2027-05-28"},
        "other": {"name": "Brightwater Orthodontics", "acct": "ACC-2302", "deal": "DL-5302", "plan": "Starter",
                  "seats": 18, "discount": 5, "city": "Fresno, California", "contact": "Lena Ortiz"},
        "twin_period": {"A": "monthly", "B": "annual"},
        "twin_discount": {"A": 0, "B": 0},
    },
    {
        "id": "s3a", "family": "S3", "flip": "seat_count_volume_tier",
        "customer": {"name": "Tamsin Robotics", "city": "Pittsburgh, Pennsylvania", "domain": "tamsinrobotics.com",
                     "contact": "Lucia Ferrer", "contact_title": "Head of Engineering Ops", "acct": "ACC-2401",
                     "deal": "DL-5401"},
        "plan": "Growth", "seats": None, "period": "annual", "requested_discount": 0,
        "offer_date": "2027-03-01", "sign_date": "2027-03-30", "valid_through": "2027-04-13",
        "call": {"date": "2027-03-11", "figure_pct": 9},
        "v1": {"date": "2027-02-15", "seats": 44},
        "stale_crm": {"amount": 21000, "closing_date": "2027-06-15"},
        "other": {"name": "Ostrander Automation", "acct": "ACC-2402", "deal": "DL-5402", "plan": "Scale", "seats": 41,
                  "discount": 11, "city": "Erie, Pennsylvania", "contact": "Victor Haas"},
        "twin_seats": {"A": 49, "B": 50},
        "twin_discount": {"A": 0, "B": 0},
        "e1": {"from": DEAL_DESK, "twins": {"A": "onboarding_waived", "B": "onboarding_waived"}},
    },
    {
        "id": "s3b", "family": "S3", "flip": "seat_count_minimum",
        "customer": {"name": "Pell & Abara Architects", "city": "Minneapolis, Minnesota", "domain": "pellabara.com",
                     "contact": "Grace Pell", "contact_title": "Managing Partner", "acct": "ACC-2501", "deal": "DL-5501"},
        "plan": "Scale", "seats": None, "period": "annual", "requested_discount": 0,
        "offer_date": "2027-03-05", "sign_date": "2027-04-05", "valid_through": "2027-04-19",
        "call": {"date": "2027-03-12", "figure_pct": 7},
        "v1": {"date": "2027-02-22", "seats": 31},
        "stale_crm": {"amount": 18800, "closing_date": "2027-08-02"},
        "other": {"name": "Halberd Design Studio", "acct": "ACC-2502", "deal": "DL-5502", "plan": "Growth",
                  "seats": 16, "discount": 4, "city": "St. Paul, Minnesota", "contact": "Nils Aarden"},
        "twin_seats": {"A": 24, "B": 26},
        "twin_discount": {"A": 0, "B": 0},
    },
    {
        "id": "s4", "family": "S4", "flip": "namesake_account",
        # Both accounts are real customers; the twins swap which one actually sent the request (and CRM order).
        "accounts": {
            "OH": {"name": "Brightline Freight", "city": "Columbus, Ohio", "domain": "brightlinefreight.com",
                   "contact": "Owen Barker", "contact_title": "Director of Logistics", "acct": "ACC-2601",
                   "deal": "DL-5601", "plan": "Growth", "seats": 30, "period": "annual", "discount": 8,
                   "offer_date": "2027-03-02", "sign_date": "2027-03-26", "valid_through": "2027-04-12",
                   "v1": {"date": "2027-02-18", "seats": 26}, "stale_crm": {"amount": 14400, "closing_date": "2027-05-14"}},
            "OR": {"name": "Brightline Freight Systems", "city": "Portland, Oregon", "domain": "brightlinefs.com",
                   "contact": "Rhea Castillo", "contact_title": "Head of Fleet Systems", "acct": "ACC-2602",
                   "deal": "DL-5602", "plan": "Scale", "seats": 28, "period": "annual", "discount": 12,
                   "offer_date": "2027-03-03", "sign_date": "2027-04-01", "valid_through": "2027-04-20",
                   "v1": {"date": "2027-02-23", "seats": 34}, "stale_crm": {"amount": 30600, "closing_date": "2027-06-11"}},
        },
        "call": {"date": "2027-03-09", "figure_pct": 16},
        "twin_requester": {"A": "OH", "B": "OR"},
    },
    {
        "id": "s4b", "family": "S4", "flip": "namesake_renewal_date",
        # Two same-name accounts both renew this spring; the manager asks for the renewal quote of the one due FIRST.
        # The twins swap the two accounts' renewal dates (and the CRM listing order).
        "accounts": {
            "CO": {"name": "Calder Logistics", "city": "Denver, Colorado", "domain": "calderlogistics.com",
                   "contact": "Mina Okafor", "contact_title": "Operations Director", "acct": "ACC-2701", "deal": "DL-5701",
                   "plan": "Growth", "seats": 42, "period": "annual", "discount": 9,
                   "v1": {"date": "2027-02-11", "seats": 38}, "stale_crm": {"amount": 19900}},
            "TX": {"name": "Calder Logistics Group", "city": "Dallas, Texas", "domain": "caldergroup.com",
                   "contact": "Evan Pruitt", "contact_title": "VP Supply Chain", "acct": "ACC-2702", "deal": "DL-5702",
                   "plan": "Scale", "seats": 33, "period": "annual", "discount": 13,
                   "v1": {"date": "2027-02-24", "seats": 29}, "stale_crm": {"amount": 33300}},
        },
        "renewal_dates": ["2027-03-29", "2027-05-21"],
        "call": {"date": "2027-03-08", "figure_pct": 17},
        "twin_first": {"A": "CO", "B": "TX"},
    },
    {
        "id": "s5", "family": "S5", "flip": "deal_slips_quarter",
        "customer": {"name": "Vantor Clinics", "city": "Columbus, Georgia", "domain": "vantorclinics.com",
                     "contact": "Rosa Delgado", "contact_title": "Chief of Staff", "acct": "ACC-2801", "deal": "DL-5801"},
        "plan": "Growth", "seats": 36, "period": "annual", "requested_discount": 0,
        "offer_date": "2027-03-04", "sign_date": "2027-03-30", "valid_through": "2027-03-31",
        "call": {"date": "2027-03-10", "figure_pct": 8},
        "v1": {"date": "2027-02-17", "seats": 31},
        "stale_crm": {"amount": 17700, "closing_date": "2027-06-18"},
        "other": {"name": "Ventura Clinic Partners", "acct": "ACC-2802", "deal": "DL-5802", "plan": "Starter", "seats": 27,
                  "discount": 3, "city": "Ventura, California", "contact": "Paul Kwan"},
        "e1": {"from": None, "twins": {"A": "slips_to_q2", "B": "confirms_q1"}},
        "twin_sign": {"A": "2027-04-14", "B": "2027-03-30"},
        "twin_discount": {"A": 0, "B": 0},
    },
]
