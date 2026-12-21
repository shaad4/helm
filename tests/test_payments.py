from dataclasses import replace

import pytest

from helm.modules.investigations.domain import Order, PaymentEvent, Refund, inspect_payments

order = Order("O", "C", "I", 100, "INR", False)
one = PaymentEvent("1", "P1", "O", "captured", 100, "INR")
two = replace(one, id="2", capture_id="P2")


def test_duplicate_with_replays():
    result = inspect_payments(order, (one, two, two, replace(one, id="3")), ())
    assert result.review_capture_id == "P2"
    assert result.unique_capture_count == 2


@pytest.mark.parametrize(
    "other",
    [
        one,
        replace(one, id="3"),
        replace(two, status="authorized"),
        replace(two, currency="USD"),
        replace(two, amount_minor=80),
    ],
)
def test_never_infer_duplicate_from_ambiguous_data(other):
    assert inspect_payments(order, (one, other), ()).review_capture_id is None


@pytest.mark.parametrize("status", ["settled", "pending"])
def test_existing_refund(status):
    assert (
        inspect_payments(order, (one, two), (Refund("P2", status),)).review_capture_id is None
    )


def test_split_tender():
    assert (
        inspect_payments(replace(order, split_tender=True), (one, two), ()).review_capture_id
        is None
    )


@pytest.mark.parametrize(
    "bad",
    [replace(two, id="1"), replace(two, order_id="X"), replace(one, id="9", amount_minor=99)],
)
def test_invalid_history(bad):
    with pytest.raises(ValueError):
        inspect_payments(order, (one, bad), ())
