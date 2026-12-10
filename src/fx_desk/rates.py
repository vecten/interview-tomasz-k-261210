from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal


@dataclass(frozen=True)
class RatePublication:
    """One euro reference rate as published by the rate feed.

    `rate` is units of `quote_ccy` per 1 EUR, e.g. quote_ccy="USD", rate=1.0713
    means 1 EUR = 1.0713 USD.
    """

    quote_ccy: str
    rate: Decimal
    fixing_date: date
    published_at: datetime


@dataclass(frozen=True)
class RateQuery:
    from_ccy: str
    to_ccy: str
    at: datetime
    entity_tz: str
    as_known_at: datetime | None = None


def resolve_rate(publications: list[RatePublication], query: RateQuery) -> Decimal | None:
    """Return how many units of `to_ccy` one unit of `from_ccy` is worth for this query."""
    raise NotImplementedError
