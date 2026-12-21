"""Business facts. The provider supplies events in capture order."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Order:
    id: str
    customer_id: str
    invoice_id: str
    amount_minor: int
    currency: str
    split_tender: bool


@dataclass(frozen=True)
class PaymentEvent:
    id: str
    capture_id: str
    order_id: str
    status: Literal["authorized", "captured", "failed"]
    amount_minor: int
    currency: str


@dataclass(frozen=True)
class Refund:
    capture_id: str
    status: Literal["pending", "settled", "failed"]


@dataclass(frozen=True)
class Finding:
    unique_capture_count: int
    review_capture_id: str | None
    reason: str


def inspect_payments(
    order: Order, events: tuple[PaymentEvent, ...], refunds: tuple[Refund, ...]
) -> Finding:
    seen: dict[str, PaymentEvent] = {}
    captures: dict[str, tuple[int, str]] = {}
    for event in events:
        if event.order_id != order.id or seen.setdefault(event.id, event) != event:
            raise ValueError("Inconsistent payment history")
        if event.status == "captured":
            value = (event.amount_minor, event.currency)
            if captures.setdefault(event.capture_id, value) != value:
                raise ValueError("Conflicting capture values")

    count = len(captures)
    if count < 2:
        return Finding(count, None, "no_duplicate")
    if (
        count != 2
        or order.split_tender
        or order.amount_minor <= 0
        or any(value != (order.amount_minor, order.currency) for value in captures.values())
    ):
        return Finding(count, None, "manual_reconciliation")
    if any(r.capture_id in captures and r.status != "failed" for r in refunds):
        return Finding(count, None, "refund_recorded")
    return Finding(count, next(reversed(captures)), "possible_duplicate")


@dataclass(frozen=True)
class Shipment:
    id: str
    order_id: str
    status: str
    disputed: bool
    proof_of_delivery: str | None


@dataclass(frozen=True)
class Snapshot:
    workspace: str
    order: Order
    payment_events: tuple[PaymentEvent, ...]
    refunds: tuple[Refund, ...]
    shipment: Shipment
