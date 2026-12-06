from shop.cart import Cart
from shop.pricing import discount_rate


def test_discount_codes_ignore_case_and_spaces():
    assert discount_rate(" save10 ") == 0.10


def test_total_without_code_is_subtotal():
    cart = Cart()
    cart.add("Notebook", 100.0)
    assert cart.total() == 100.0


def test_total_with_save10():
    cart = Cart()
    cart.add("Notebook", 100.0)
    assert cart.total("SAVE10") == 90.0


def test_unknown_code_gives_no_discount():
    cart = Cart()
    cart.add("Pen", 2.5, quantity=4)
    assert cart.total("NOPE") == 10.0
