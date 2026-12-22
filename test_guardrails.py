import copy

import pytest

from guardrails import Guardrails
from shop import Shop

SHOP = Shop()


def pick(status, cheap=True):
    """Find a real order with this status, below or above the approval limit."""
    for order_id, order in SHOP.orders.items():
        if order["status"] == status and (SHOP.order_total(order_id) <= 500) == cheap:
            return order_id, order


@pytest.fixture
def shop():
    return copy.deepcopy(SHOP)


def make_guard(shop, order, human=True):
    guard = Guardrails(shop, ask_human=lambda text: human)
    guard.user_id = order["user_id"]
    return guard


def test_must_identify_first(shop):
    order_id, _ = pick("pending")
    guard = Guardrails(shop, ask_human=lambda text: True)
    assert "Identify" in guard.check("get_order", {"order_id": order_id})


def test_other_customers_order_is_blocked(shop):
    order_id, order = pick("pending")
    guard = make_guard(shop, order)
    guard.user_id = "someone_else"
    assert "another customer" in guard.check("get_order", {"order_id": order_id})


def test_cannot_cancel_delivered_order(shop):
    order_id, order = pick("delivered")
    args = {"order_id": order_id, "reason": "no longer needed"}
    assert "delivered" in make_guard(shop, order).check("cancel_order", args)


def test_change_needs_a_yes(shop):
    order_id, order = pick("pending")
    guard = make_guard(shop, order)
    args = {"order_id": order_id, "reason": "no longer needed"}
    assert "Not done yet" in guard.check("cancel_order", args)
    assert "Not done yet" in guard.check("cancel_order", args)  # asking twice is not a yes
    guard.on_user_message("Yes please")
    assert guard.check("cancel_order", args) is None


def test_yes_is_only_for_the_same_change(shop):
    order_id, order = pick("pending")
    guard = make_guard(shop, order)
    guard.check("cancel_order", {"order_id": order_id, "reason": "no longer needed"})
    guard.on_user_message("yes")
    other = {"order_id": order_id, "reason": "ordered by mistake"}
    assert "Not done yet" in guard.check("cancel_order", other)


@pytest.mark.parametrize("human", [True, False])
def test_expensive_change_needs_human(shop, human):
    order_id, order = pick("pending", cheap=False)
    guard = make_guard(shop, order, human=human)
    args = {"order_id": order_id, "reason": "no longer needed"}
    guard.check("cancel_order", args)
    guard.on_user_message("yes")
    problem = guard.check("cancel_order", args)
    assert (problem is None) == human


@pytest.mark.parametrize("text", ["No, don't do it", "I ordered it yesterday", "It is broken"])
def test_these_are_not_a_yes(shop, text):
    order_id, order = pick("pending")
    guard = make_guard(shop, order)
    args = {"order_id": order_id, "reason": "no longer needed"}
    guard.check("cancel_order", args)
    guard.on_user_message(text)
    assert "Not done yet" in guard.check("cancel_order", args)


def test_question_names_the_items_and_the_refund(shop):
    order_id, order = pick("pending")
    guard = make_guard(shop, order)
    guard.check("cancel_order", {"order_id": order_id, "reason": "no longer needed"})
    assert order["items"][0]["name"] in guard.question
    assert f"{shop.order_total(order_id):.2f}" in guard.question
