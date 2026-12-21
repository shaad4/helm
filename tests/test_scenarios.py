import json
from collections import Counter

from helm.modules.investigations.application import investigate
from helm.modules.investigations.infrastructure import FixtureMerchant
from helm.scenarios import generate


def test_reproducible_split(tmp_path):
    rows = generate(42)
    assert rows == generate(42) and rows != generate(43)
    assert len({row["scenario_id"] for row in rows}) == 120
    assert Counter(row["split"] for row in rows) == {"development": 80, "held-out": 40}
    path = tmp_path / "example.json"
    for row in rows:
        if row["split"] != "development":
            continue
        expected = row.pop("expected")
        path.write_text(json.dumps(row))
        result = investigate(
            FixtureMerchant(path),
            row["workspace"],
            row["verified_customer_id"],
            row["order"]["id"],
        )
        assert result.payment.reason == expected["reason"]
        assert result.payment.review_capture_id == expected["review_capture_id"]
        assert result.delivery_issue == expected["delivery_issue"]
