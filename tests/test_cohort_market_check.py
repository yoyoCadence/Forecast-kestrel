import httpx
import pytest

from kestrel.cohort_market_check import check_contract
from kestrel.markets import Polymarket

ROW = {
    "contract_id": "12345", "contract_url": "https://polymarket.com/event/fixture",
    "target": "Eagles", "first_outcome": "Colts",
}


def check(*, alternate=None, **overrides):
    def response(request):
        if request.url.path == "/markets/12345":
            return httpx.Response(200, json=market)
        assert request.url.path == "/markets/slug/fixture"
        if alternate is None:
            return httpx.Response(404)
        return httpx.Response(200, json=alternate)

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


def test_exact_slug_lookup_can_confirm_a_payout_missing_from_the_id_lookup():
    alternate = {
        "id": "12345", "slug": "fixture", "closed": True, "resolutionStatus": "resolved",
        "outcomes": ["Colts", "Eagles"], "outcomePrices": ["1", "0"],
        "closedTime": "2026-12-13 22:00:00+00",
    }
    args = {"closed": False, "umaResolutionStatus": None}
    result = check(alternate=alternate, **args)
    assert result["status"] == "binary_payout"
    assert result["market_outcome"] == "no"
    assert result["settlement_url"] == "https://gamma-api.polymarket.com/markets/slug/fixture"
    assert check(alternate={**alternate, "id": "54321"}, **args)["status"] == "requires_review"
    assert check(
        alternate={**alternate, "resolutionStatus": "disputed"}, **args
    )["status"] == "provider_pending"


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


def run_with(handler, row=ROW):
    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        return check_contract(Polymarket(http), row)


def test_contract_id_must_be_a_gamma_number():
    with pytest.raises(ValueError, match="Invalid Gamma contract ID"):
        run_with(lambda request: httpx.Response(200, json={}), {**ROW, "contract_id": "12/../34"})


@pytest.mark.parametrize("response", [
    httpx.Response(500),                                    # provider error → LedgerError
    httpx.Response(404),                                    # unknown ID
    httpx.Response(200, text="not json"),                   # unreadable body
    httpx.Response(200, json=["a list"]),                   # not a market row
    httpx.Response(200, json={"id": "12345", "slug": "fixture"}),   # no boolean "closed"
])
def test_missing_or_unreadable_gamma_row_is_provider_unavailable(response):
    result = run_with(lambda request: response)
    assert result["status"] == "provider_unavailable"
    assert result["reason"] == "Missing or invalid Gamma row"
    assert "market_outcome" not in result
    assert result["settlement_url"] == "https://gamma-api.polymarket.com/markets/12345"


def test_failed_slug_lookup_leaves_an_open_market_pending():
    def response(request):
        if request.url.path == "/markets/12345":
            return httpx.Response(200, json={
                "id": "12345", "slug": "fixture", "closed": False, "outcomes": ["Colts", "Eagles"],
                "outcomePrices": ["0.4", "0.6"],
            })
        return httpx.Response(503)          # the exact-slug lookup is down
    result = run_with(response)
    assert result["status"] == "provider_pending"
    assert result["settlement_url"] == "https://gamma-api.polymarket.com/markets/12345"


@pytest.mark.parametrize("outcomes", [
    ["Colts", "Eagles", "Draw"],            # not two outcomes
    ["Colts", " "],                         # blank label
    ["Colts", 7],                           # not text
    '{"not": "an array"}',
])
def test_malformed_outcome_labels_require_review(outcomes):
    result = check(outcomes=outcomes)
    assert result["status"] == "requires_review"
    assert result["reason"] == "Outcome labels differ from archive"


def test_yes_target_needs_a_yes_no_contract():
    row = {**ROW, "target": "Yes", "first_outcome": "Yes"}
    market = {"id": "12345", "slug": "fixture", "closed": True, "umaResolutionStatus": "resolved",
              "outcomes": ["Yes", "Maybe"], "outcomePrices": ["1", "0"]}
    result = run_with(lambda request: httpx.Response(200, json=market), row)
    assert result["status"] == "requires_review"
    yes_no = run_with(lambda request: httpx.Response(200, json={**market, "outcomes": ["Yes", "No"]}), row)
    assert (yes_no["status"], yes_no["market_outcome"]) == ("binary_payout", "yes")


def test_check_cohort_reads_only_the_selected_contracts():
    from kestrel.cohort_market_check import check_cohort

    seen = []

    def response(request):
        seen.append(request.url.path)
        contract = request.url.path.rsplit("/", 1)[-1]
        return httpx.Response(200, json={
            "id": contract, "slug": "fixture", "closed": True, "umaResolutionStatus": "resolved",
            "outcomes": ["Colts", "Eagles"], "outcomePrices": ["0", "1"],
        })

    rows = {key: {**ROW, "contract_id": key, "category": "sports"} for key in ("111", "222", "333")}
    with httpx.Client(transport=httpx.MockTransport(response)) as http:
        results = check_cohort(Polymarket(http), rows, {"111", "333"}, verify_binance=True)
    assert [r["contract_id"] for r in results] == ["111", "333"]
    assert all(r["status"] == "binary_payout" and "price_fixing" not in r for r in results)
    assert seen == ["/markets/111", "/markets/333"]
