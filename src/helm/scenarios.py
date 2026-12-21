"""Generate reproducible offline regression cases without exposing labels to the reader."""

import argparse
import json
from pathlib import Path
from random import Random
from typing import Any

# Each scenario family has ten development cases and five reserved variants.
EXPECTED = {
    "duplicate": "possible_duplicate",
    "replay": "no_duplicate",
    "authorization": "no_duplicate",
    "settled": "refund_recorded",
    "pending": "refund_recorded",
    "split": "manual_reconciliation",
    "mismatch": "manual_reconciliation",
    "three": "manual_reconciliation",
}


def generate(seed: int) -> list[dict[str, Any]]:
    rng = Random(seed)
    rows = []
    for family, reason in EXPECTED.items():
        for index in range(15):
            key = f"{family}-{index:02}"
            order = f"O-{key}"
            customer = f"C-{key}"
            amount = rng.randint(100, 9999999)
            first = {
                "id": "evt-1",
                "capture_id": "P1",
                "amount_minor": amount,
                "currency": "INR",
                "order_id": order,
                "status": "captured",
            }
            second = {**first, "id": "evt-2", "capture_id": "P2"}
            if family == "replay":
                second = {**first, "id": "evt-2"}
            elif family == "authorization":
                second["status"] = "authorized"
            elif family == "mismatch":
                second["amount_minor"] = amount + 1
            events = [first, second, second]
            if family == "three":
                events.append({**first, "id": "evt-3", "capture_id": "P3"})
            refunds = (
                [{"capture_id": "P2", "status": family}]
                if family in {"pending", "settled"}
                else []
            )
            disputed = index % 2 == 0
            rows.append(
                {
                    "scenario_id": key,
                    "synthetic": True,
                    "split": "development" if index < 10 else "held-out",
                    "workspace": "demo-store",
                    "verified_customer_id": customer,
                    "order": {
                        "id": order,
                        "customer_id": customer,
                        "invoice_id": "I-" + key,
                        "amount_minor": amount,
                        "currency": "INR",
                        "split_tender": family == "split",
                    },
                    "payment_events": events,
                    "refunds": refunds,
                    "shipment": {
                        "id": "S-" + key,
                        "order_id": order,
                        "status": "delivered",
                        "disputed": disputed,
                        "proof_of_delivery": None if disputed else "receipt-" + key,
                    },
                    "expected": {
                        "reason": reason,
                        "review_capture_id": "P2" if family == "duplicate" else None,
                        "delivery_issue": "open" if disputed else "undisputed",
                    },
                }
            )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    for row in generate(args.seed):
        folder = Path(".local/scenarios") / row["split"]
        folder.mkdir(exist_ok=True, parents=True)
        (folder / (row["scenario_id"] + ".json")).write_text(json.dumps(row, indent=2) + "\n")


if __name__ == "__main__":
    main()
