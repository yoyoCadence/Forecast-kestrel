import httpx
import pytest

from kestrel.cohort_market_check import check_contract
from kestrel.markets import Polymarket

ROW = {
    "contract_id": "12345", "contract_url": "https://polymarket.com/event/fixture",
    "target": "Eagles", "first_outcome": "Colts",
}


def check(**overrides):
    def response(request):
        assert str(request.url) == "https://gamma-api.polymarket.com/markets/12345"
        return httpx.Response(200, json=market)

    market = {
        "id": "12345", "slug": "fixture", "outcomes": '["Colts", "Eagles"]',
        "closed": True, "umaResolutionStatus": "resolved", "outcomePrices": '["0", "1"]',
        "closedTime": "2026-12-13 22:00:00+00", "description": "Fixture rules",
        **overrides,
    }
    with httpx.Client(transport=httpx.MockTransport(response)) as http:
        return check_contract(Polymarket(http), ROW)


def test_finalized_named_payout_is_relative_to_archived_target():
    result = check()
    assert result["status"] == "binary_payout"
    assert result["market_outcome"] == "yes"
    assert result["winning_label"] == "Eagles"
    assert result["provider_closed_at"] == "2026-12-13T22:00:00+00:00"
    assert "effective_at" not in result
    assert check(outcomePrices=["1", "0"])["market_outcome"] == "no"
    assert check(outcomePrices=["0.5", "0.5"])["market_outcome"] == "void"


@pytest.mark.parametrize(("values", "status"), [
    ({"id": "321"}, "requires_review"),
    ({"slug": "other-market"}, "requires_review"),
    ({"outcomes": ["Eagles", "Colts"]}, "requires_review"),
    ({"outcomes": ["Colts", "Giants"]}, "requires_review"),
    ({"closed": False}, "provider_pending"),
    ({"umaResolutionStatus": "disputed"}, "provider_pending"),
    ({"outcomePrices": ["0.99999999999999999999", "0.00000000000000000001"]}, "requires_review"),
    ({"outcomePrices": ["NaN", "1"]}, "requires_review"),
])
def test_unverified_state_has_no_market_outcome(values, status):
    result = check(**values)
    assert result["status"] == status
    assert "market_outcome" not in result
