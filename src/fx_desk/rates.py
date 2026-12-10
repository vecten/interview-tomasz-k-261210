import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_EVEN, Context, Decimal
from zoneinfo import ZoneInfo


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


COVERED_FROM = date(2025, 4, 1)
COVERED_TO = date(2025, 4, 30)

_CCY = re.compile(r"[A-Z]{3}")
_ROUND = Context(prec=6, rounding=ROUND_HALF_EVEN)


def _validate(query: RateQuery) -> None:
    if query.at.utcoffset() is None:
        raise ValueError("at must be timezone-aware")
    if query.as_known_at is not None and query.as_known_at.utcoffset() is None:
        raise ValueError("as_known_at must be timezone-aware")
    for name in ("from_ccy", "to_ccy"):
        if not _CCY.fullmatch(getattr(query, name)):
            raise ValueError(f"{name} must be three upper-case letters")


def _rates_by_date(
    publications: list[RatePublication], ccy: str, as_known_at: datetime | None
) -> dict[date, RatePublication]:
    """Latest-published usable publication per fixing date for one currency."""
    best: dict[date, RatePublication] = {}
    for pub in publications:
        if pub.quote_ccy != ccy:
            continue
        if as_known_at is not None and pub.published_at > as_known_at:
            continue
        current = best.get(pub.fixing_date)
        if current is None or pub.published_at > current.published_at:
            best[pub.fixing_date] = pub
    return best


def resolve_rate(publications: list[RatePublication], query: RateQuery) -> Decimal | None:
    """Return how many units of `to_ccy` one unit of `from_ccy` is worth for this query."""
    _validate(query)
    if query.from_ccy == query.to_ccy:
        return Decimal(1)

    try:
        day = query.at.astimezone(ZoneInfo(query.entity_tz)).date()
    except OverflowError:  # local date outside years 1-9999, so outside the covered period
        return None
    if not COVERED_FROM <= day <= COVERED_TO:
        return None

    quoted = [c for c in (query.from_ccy, query.to_ccy) if c != "EUR"]
    tables = [_rates_by_date(publications, c, query.as_known_at) for c in quoted]
    common = set.intersection(*(set(t) for t in tables))
    usable = [d for d in common if d <= day]
    if not usable:
        return None
    chosen = max(usable)
    values = {c: t[chosen].rate for c, t in zip(quoted, tables, strict=True)}

    if query.from_ccy == "EUR":
        return values[query.to_ccy]
    if query.to_ccy == "EUR":
        return _ROUND.divide(Decimal(1), values[query.from_ccy])
    return _ROUND.divide(values[query.to_ccy], values[query.from_ccy])
