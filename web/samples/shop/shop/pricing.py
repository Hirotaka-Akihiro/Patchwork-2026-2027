"""Prices and discount codes for the demo shop."""

DISCOUNTS = {"SAVE10": 0.10, "SAVE25": 0.25}


def discount_rate(code):
    """Return the discount rate for a code, or 0.0 if the code is unknown."""
    return DISCOUNTS.get(code.strip().upper(), 0.0)


def apply_discount(amount, code):
    """Return the amount to pay after applying a discount code."""
    rate = discount_rate(code)
    return amount * rate
