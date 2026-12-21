from dataclasses import dataclass
from typing import Protocol

from .domain import Finding, Snapshot, inspect_payments


class MerchantReader(Protocol):
    def read(self, workspace: str, order_id: str) -> Snapshot: ...


@dataclass(frozen=True)
class Investigation:
    payment: Finding
    delivery_issue: str
    proof_available: bool
    requires_approval: bool


def investigate(
    provider: MerchantReader, workspace: str, customer_id: str, order_id: str
) -> Investigation:
    data = provider.read(workspace, order_id)
    if (data.workspace, data.order.id, data.order.customer_id, data.shipment.order_id) != (
        workspace,
        order_id,
        customer_id,
        order_id,
    ):
        raise LookupError("Order not found")
    result = inspect_payments(data.order, data.payment_events, data.refunds)
    return Investigation(
        result,
        "open" if data.shipment.disputed else "undisputed",
        bool(data.shipment.proof_of_delivery),
        result.review_capture_id is not None,
    )
