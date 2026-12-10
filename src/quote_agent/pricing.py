"""Pricing tools: quantity discounts, delivery by postcode, GST and deadline checks.

All money maths lives here in plain Python, never in the model.
"""

from __future__ import annotations

from datetime import date, timedelta

from .models import Product, Quote, QuoteLine

GST_RATE = 0.10

# (minimum quantity, discount rate), highest tier first
DISCOUNT_TIERS = ((50, 0.12), (20, 0.08), (10, 0.05))

# Flat delivery fee per order plus a per-unit charge, by state.
DELIVERY_RATES = {
    "VIC": (95.0, 6.0),
    "NSW": (150.0, 9.0),
    "ACT": (160.0, 9.0),
    "QLD": (180.0, 11.0),
    "SA": (170.0, 10.0),
    "TAS": (220.0, 14.0),
    "WA": (290.0, 18.0),
    "NT": (320.0, 20.0),
}


def state_for_postcode(postcode: str) -> str:
    """Map an Australian postcode to its state. Raises ValueError for anything invalid."""
    if not (postcode.isdigit() and len(postcode) == 4):
        raise ValueError(f"Not a valid Australian postcode: {postcode!r}")
    code = int(postcode)
    if 2600 <= code <= 2618 or 2900 <= code <= 2920:
        return "ACT"
    if 800 <= code <= 999:
        return "NT"
    state = {"2": "NSW", "3": "VIC", "4": "QLD", "5": "SA", "6": "WA", "7": "TAS", "8": "VIC", "9": "QLD"}.get(postcode[0])
    if state is None:
        raise ValueError(f"Not a valid Australian postcode: {postcode!r}")
    return state


def discount_rate(quantity: int) -> float:
    for minimum, rate in DISCOUNT_TIERS:
        if quantity >= minimum:
            return rate
    return 0.0


def delivery_cost(postcode: str, quantity: int) -> float:
    base, per_unit = DELIVERY_RATES[state_for_postcode(postcode)]
    return round(base + per_unit * quantity, 2)


def check_deadline(lead_time_days: int, needed_by: str | None, today: date | None = None) -> tuple[bool | None, str]:
    """Compare lead time against the customer's deadline. Allows 3 days for delivery."""
    if not needed_by:
        return None, f"Ready to dispatch in about {lead_time_days} days."
    today = today or date.today()
    try:
        deadline = date.fromisoformat(needed_by)
    except ValueError:
        return None, f"Couldn't read the deadline {needed_by!r}; lead time is about {lead_time_days} days."
    arrival = today + timedelta(days=lead_time_days + 3)
    if arrival <= deadline:
        return True, f"Estimated arrival {arrival.isoformat()}, before the {deadline.isoformat()} deadline."
    return False, f"Estimated arrival {arrival.isoformat()}, after the {deadline.isoformat()} deadline."


def build_quote(product: Product, quantity: int, postcode: str, needed_by: str | None,
                today: date | None = None) -> Quote:
    if quantity < 1:
        raise ValueError("Quantity must be at least 1")
    line_total = round(product.unit_price * quantity, 2)
    rate = discount_rate(quantity)
    discount = round(line_total * rate, 2)
    delivery = delivery_cost(postcode, quantity)
    subtotal = round(line_total - discount + delivery, 2)
    gst = round(subtotal * GST_RATE, 2)
    # Out-of-stock items take an extra two weeks to manufacture.
    lead_time = product.lead_time_days + (14 if product.stock < quantity else 0)
    deadline_ok, deadline_note = check_deadline(lead_time, needed_by, today)
    return Quote(
        line=QuoteLine(sku=product.sku, name=product.name, quantity=quantity,
                       unit_price=product.unit_price, line_total=line_total),
        discount_rate=rate,
        discount=discount,
        delivery=delivery,
        subtotal=subtotal,
        gst=gst,
        total=round(subtotal + gst, 2),
        lead_time_days=lead_time,
        deadline_ok=deadline_ok,
        deadline_note=deadline_note,
    )
