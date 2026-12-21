from dataclasses import dataclass
from typing import Literal
from uuid import UUID


@dataclass(frozen=True)
class Inbound:
    external_id: str
    customer_ref: str
    thread_ref: str
    order_ref: str
    message: str
    issues: tuple[Literal["payment", "delivery"], ...]


class Conflict(Exception):
    """A message identifier was reused for different content."""


@dataclass(frozen=True)
class Receipt:
    id: UUID
    status: str = "accepted"
