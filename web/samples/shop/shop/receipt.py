"""Printable receipts for the demo shop."""

from shop.cart import Cart


def format_line(name, price, quantity):
    """Return one receipt line."""
    return f"{quantity} x {name:<12} {price * quantity:>8.2f}"


def print_receipt(cart: Cart, code=""):
    """Return the full receipt text for a cart."""
    lines = [format_line(name, price, qty) for name, price, qty in cart.items]
    lines.append(f"{'Total':<16} {cart.total(code):>8.2f}")
    return "\n".join(lines)
