import json
import re
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import parse_qs, urlsplit

import httpx
from pydantic import ValidationError

from .ledger import LedgerError
from .models import Event, MarketImport, MarketQuote, MarketResolutionCheck, OrderBook

GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"

MARKET_HOSTS = {"polymarket.com", "www.polymarket.com"}


def market_slug(url: str) -> str:
    parsed = urlsplit(url)
    parts = parsed.path.strip("/").split("/")
    slug = parse_qs(parsed.query).get("marketSlug", [parts[-1]])[0]
    if (
        parsed.scheme != "https"
        or parsed.netloc not in MARKET_HOSTS
        or len(parts) not in {2, 3}
        or parts[0] not in {"event", "market"}
        or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,239}", slug)
    ):
        raise LedgerError(422, "Provide an HTTPS Polymarket event or individual market URL")
    return slug


def array(value):
    parsed = json.loads(value) if isinstance(value, str) else value
    if not isinstance(parsed, list):
        raise TypeError("Expected an array")
    return parsed


def parse_provider_close(value):
    if not isinstance(value, str):
        return None
    try:
        date = datetime.fromisoformat(value)
    except ValueError:
        return None
    return date.astimezone(UTC) if date.tzinfo else None


class Polymarket:
    def __init__(self, http=None):
        self.http = http or httpx.Client(timeout=10)

    def request(self, url, *, missing_ok=False, **kwargs):
        try:
            response = self.http.get(url, **kwargs)
            if missing_ok and response.status_code == 404:
                return None
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as err:
            raise LedgerError(502, "Polymarket data is currently unavailable") from err

    def lookup(self, slug: str):
        market = self.request(f"{GAMMA}/markets/slug/{slug}", missing_ok=True)
        if market is None:
            event = self.request(f"{GAMMA}/events/slug/{slug}", missing_ok=True)
            markets = event.get("markets") if isinstance(event, dict) else None
            if not isinstance(markets, list) or len(markets) != 1:
                raise LedgerError(422, "Select the exact binary market within the Polymarket event")
            market = markets[0]
        return market

    def import_event(self, spec: MarketImport) -> Event:
        market = self.lookup(market_slug(str(spec.url)))
        try:
            outcomes = [str(outcome).casefold() for outcome in array(market["outcomes"])]
            tokens = [str(token) for token in array(market["clobTokenIds"])]
            if sorted(outcomes) != ["no", "yes"] or len(tokens) != 2 or len(set(tokens)) != 2:
                raise ValueError("Expected exactly two outcomes")
            if not all(token.isascii() and token.isdigit() for token in tokens):
                raise ValueError("Invalid token IDs")
            condition = market["conditionId"]
            if not isinstance(condition, str) or not re.fullmatch(r"0x[0-9a-fA-F]{64}", condition):
                raise ValueError("Invalid market condition ID")
            return Event(
                slug=spec.slug,
                question=market["question"],
                rules=market["description"],
                deadline=spec.deadline,
                group=spec.group,
                category=spec.category,
                resolution_sources=[spec.url],
                market_url=spec.url,
                market_condition_id=condition,
                market_yes_token=tokens[outcomes.index("yes")],
                market_no_token=tokens[outcomes.index("no")],
            )
        except (KeyError, TypeError, ValueError, ValidationError) as err:
            raise LedgerError(422, "This market lacks verifiable binary outcome rules") from err

    def quote(self, event: Event) -> MarketQuote:
        def book(token):
            data = self.request(f"{CLOB}/book", params={"token_id": token}, missing_ok=True)
            if data is None:
                return OrderBook(bids=[], asks=[])
            if not isinstance(data, dict) or data.get("asset_id") != token:
                raise LedgerError(502, "Order book asset did not match the imported token")
            try:
                return OrderBook.model_validate({key: data[key] for key in ("bids", "asks")})
            except (KeyError, ValidationError) as err:
                raise LedgerError(502, "Polymarket returned an invalid order book") from err

        yes = book(event.market_yes_token)
        no = book(event.market_no_token)
        return MarketQuote(observed_at=datetime.now(UTC), yes=yes, no=no)

    def historical_price(self, event: Event, cutoff: datetime):
        data = self.request(
            "https://data-api.polymarket.com/v2/prices-history",
            params={"token_id": event.market_yes_token, "as_of": int(cutoff.timestamp())},
        )
        try:
            candidates = [
                (datetime.fromtimestamp(row["timestamp"], UTC), float(row["price"]))
                for row in data["data"]
            ]
        except (KeyError, TypeError, ValueError, OverflowError, OSError) as err:
            raise LedgerError(502, "Polymarket returned invalid price history") from err
        eligible = [
            (timestamp, price)
            for timestamp, price in candidates
            if timedelta() <= cutoff - timestamp <= timedelta(days=1) and 0 <= price <= 1
        ]
        if not eligible:
            raise LedgerError(404, "No historical price within 24 hours before the cut-off")
        return max(eligible, key=lambda item: item[0])

    def resolution_check(self, event: Event) -> MarketResolutionCheck:
        condition = event.market_condition_id
        try:
            market = self.lookup(market_slug(str(event.market_url)))
        except LedgerError as error:
            return MarketResolutionCheck(
                status="provider_unavailable",
                reason=str(error),
                condition_id=condition,
            )
        if not isinstance(market, dict) or not isinstance(market.get("closed"), bool):
            return MarketResolutionCheck(
                status="provider_unavailable",
                reason="Invalid provider response",
                condition_id=condition,
            )
        if (
            market.get("conditionId") != condition
            or " ".join(str(market.get("question", "")).split()) != " ".join(event.question.split())
            or " ".join(str(market.get("description", "")).split()) != " ".join(event.rules.split())
        ):
            return MarketResolutionCheck(
                status="requires_review",
                reason="The provider contract or its rules changed",
                condition_id=condition,
            )
        if not market["closed"] or market.get("umaResolutionStatus") != "resolved":
            return MarketResolutionCheck(
                status="provider_pending",
                reason="The provider has not finalized the payout",
                condition_id=condition,
            )
        try:
            labels = [str(label).casefold() for label in array(market["outcomes"])]
            prices = [Decimal(str(price)) for price in array(market["outcomePrices"])]
            binary = sorted(labels) == ["no", "yes"] and sorted(prices) == [0, 1]
        except (InvalidOperation, KeyError, TypeError, ValueError):
            binary = False
        if not binary:
            return MarketResolutionCheck(
                status="requires_review",
                reason="The final payout is not a binary Yes or No",
                condition_id=condition,
            )
        observed_close = parse_provider_close(market.get("closedTime"))
        return MarketResolutionCheck(
            status="verified",
            reason="Final binary payout matches the frozen contract",
            outcome=labels[prices.index(1)],
            provider_closed_at=observed_close,
            condition_id=condition,
        )

    def outcome(self, event: Event):
        check = self.resolution_check(event)
        if check.outcome is None:
            status = 502 if check.status == "provider_unavailable" else 409
            raise LedgerError(status, check.reason)
        return check.outcome

    def discover(self, query, limit):
        payload = self.request(
            f"{GAMMA}/public-search",
            params={
                "q": query,
                "events_status": "active",
                "limit_per_type": limit,
            },
        )
        events = payload.get("events") or [] if isinstance(payload, dict) else None
        if not isinstance(events, list):
            raise LedgerError(502, "Polymarket data is currently unavailable")
        matches = []
        for event in events:
            markets = event.get("markets") if isinstance(event, dict) else None
            for market in markets if isinstance(markets, list) else []:
                if not isinstance(market, dict):
                    continue
                if market.get("active") is not True or market.get("closed") is not False:
                    continue
                if not market.get("slug") or not market.get("question") or not event.get("slug"):
                    continue
                matches.append(
                    {
                        "question": market["question"],
                        "event_slug": event["slug"],
                        "url": f"https://polymarket.com/event/{event['slug']}/{market['slug']}",
                        "provider_end_at": market.get("endDate"),
                    }
                )
                if len(matches) == limit:
                    return matches
        return matches
