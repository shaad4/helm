from pathlib import Path

import pytest

from helm.modules.investigations.application import investigate
from helm.modules.investigations.infrastructure import FixtureMerchant

merchant = FixtureMerchant(Path("fixtures/duplicate-payment.json"))


def test_independent_issues():
    result = investigate(merchant, "demo-store", "C1", "O-2048")
    assert result.payment.review_capture_id == "P2"
    assert result.requires_approval and not result.proof_available
    assert result.delivery_issue == "open"


@pytest.mark.parametrize(
    "scope",
    [("other", "C1", "O-2048"), ("demo-store", "C2", "O-2048"), ("demo-store", "C1", "other")],
)
def test_scope(scope):
    with pytest.raises(LookupError):
        investigate(merchant, *scope)
