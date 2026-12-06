"""Shopping cart for the demo shop."""

from shop.pricing import apply_discount


class Cart:
    """A list of items with prices and quantities."""

    def __init__(self):
        self.items = []

    def add(self, name, price, quantity=1):
        """Add an item to the cart."""
        self.items.append((name, price, quantity))

    def subtotal(self):
        """Return the price of all items before discounts."""
        return sum(price * quantity for _, price, quantity in self.items)

    def total(self, code=""):
        """Return the amount to pay, after an optional discount code."""
        return round(apply_discount(self.subtotal(), code), 2)
