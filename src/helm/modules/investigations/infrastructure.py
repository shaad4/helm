from pathlib import Path

from pydantic import TypeAdapter

from .domain import Snapshot


class FixtureMerchant:
    def __init__(self, path: Path):
        # Only business fields enter the investigation. Labels are ignored.
        self.snapshot = TypeAdapter(Snapshot).validate_json(path.read_bytes(), strict=True)

    def read(self, workspace: str, order_id: str) -> Snapshot:
        if (workspace, order_id) != (self.snapshot.workspace, self.snapshot.order.id):
            raise LookupError("Order not found")
        return self.snapshot
