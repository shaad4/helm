"""Run from the repository root with PYTHONPATH=src uv run python -m helm.demo."""

import json
from dataclasses import asdict
from pathlib import Path

from helm.modules.investigations.application import investigate
from helm.modules.investigations.infrastructure import FixtureMerchant


def main() -> None:
    merchant = FixtureMerchant(Path("fixtures/duplicate-payment.json"))
    report = investigate(merchant, "demo-store", "C1", "O-2048")
    print(json.dumps(asdict(report), indent=2))


if __name__ == "__main__":
    main()
