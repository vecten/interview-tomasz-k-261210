from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfoNotFoundError

import pytest

from fx_desk import rates
from fx_desk.data import load_store
from fx_desk.rates import RatePublication, RateQuery, resolve_rate

WARSAW = "Europe/Warsaw"


def pub(ccy: str, rate: str, fixing_date: date, published_at: str) -> RatePublication:
    return RatePublication(ccy, Decimal(rate), fixing_date, datetime.fromisoformat(published_at))


usd_tue = pub("USD", "1.0713", date(2025, 4, 8), "2025-04-08T14:00:00Z")
usd_fri = pub("USD", "1.0794", date(2025, 4, 11), "2025-04-11T14:00:00Z")
publications = [usd_tue, usd_fri]


def query(from_ccy: str, to_ccy: str, at: str) -> RateQuery:
    return RateQuery(from_ccy, to_ccy, datetime.fromisoformat(at), WARSAW)


def test_same_currency_is_one():
    assert resolve_rate(publications, query("USD", "USD", "2025-04-08T12:00:00+02:00")) == 1


def test_eur_to_usd_on_a_fixing_day():
    result = resolve_rate(publications, query("EUR", "USD", "2025-04-08T17:00:00+02:00"))
    assert result == Decimal("1.0713")


def test_usd_to_eur_is_the_inverse():
    result = resolve_rate(publications, query("USD", "EUR", "2025-04-08T17:00:00+02:00"))
    assert result == Decimal("0.933445")


def test_saturday_uses_fridays_rate():
    result = resolve_rate(publications, query("EUR", "USD", "2025-04-12T11:00:00+02:00"))
    assert result == Decimal("1.0794")


def test_correction_replaces_original():
    corrected = pub("USD", "1.0726", date(2025, 4, 9), "2025-04-10T08:15:00Z")
    original = pub("USD", "1.0717", date(2025, 4, 9), "2025-04-09T14:00:00Z")
    result = resolve_rate([corrected, original], query("EUR", "USD", "2025-04-09T17:00:00+02:00"))
    assert result == Decimal("1.0726")


# Real rates from data/rates.csv. Keep them apart from the fixture list above, which has a
# different USD rate for 11 April.
CSV_PUBLICATIONS = load_store().publications

BERLIN = "Europe/Berlin"
NEW_YORK = "America/New_York"
TOKYO = "Asia/Tokyo"


def csv_query(
    from_ccy: str, to_ccy: str, at: str, entity_tz: str = WARSAW, known: str | None = None
) -> RateQuery:
    as_known_at = None if known is None else datetime.fromisoformat(known)
    return RateQuery(from_ccy, to_ccy, datetime.fromisoformat(at), entity_tz, as_known_at)


@pytest.mark.parametrize(
    ("rate_query", "expected"),
    [
        pytest.param(
            csv_query("EUR", "USD", "2025-04-21T09:30:00+02:00", BERLIN),
            Decimal("1.0803"),
            id="E1-easter-monday",
        ),
        pytest.param(
            csv_query("EUR", "PLN", "2025-04-30T17:00:00+02:00"),
            Decimal("4.3096"),
            id="E2-later-correction-of-earlier-day",
        ),
        pytest.param(
            csv_query("EUR", "PLN", "2025-04-29T17:00:00+02:00", known="2025-05-02T12:00:00+02:00"),
            Decimal("4.3029"),
            id="E3-original-before-correction",
        ),
        pytest.param(
            csv_query("EUR", "USD", "2025-04-09T17:00:00+02:00", known="2025-04-09T13:59:59Z"),
            Decimal("1.0713"),
            id="E4-known-before-publication",
        ),
        pytest.param(
            csv_query("EUR", "USD", "2025-04-09T17:00:00+02:00", known="2025-04-10T08:15:00Z"),
            Decimal("1.0726"),
            id="E5-known-at-boundary",
        ),
        pytest.param(
            csv_query("USD", "PLN", "2025-04-08T17:00:00+02:00"),
            Decimal("4.00205"),
            id="E6-cross-six-digits",
        ),
        pytest.param(
            csv_query("JPY", "EUR", "2025-04-04T10:00:00+09:00", TOKYO),
            Decimal("0.00614477"),
            id="E7-inverse-six-digits",
        ),
        pytest.param(
            csv_query("EUR", "USD", "2025-04-09T09:00:00+02:00"),
            Decimal("1.0726"),
            id="E8-before-publication",
        ),
        pytest.param(
            csv_query("EUR", "USD", "2025-04-13T21:00:00-04:00", NEW_YORK),
            Decimal("1.0744"),
            id="E9-new-york-sunday",
        ),
        pytest.param(
            csv_query("EUR", "JPY", "2025-04-14T07:30:00+09:00", TOKYO),
            Decimal("165.53"),
            id="E10-tokyo-monday",
        ),
        pytest.param(
            csv_query("EUR", "JPY", "2025-04-10T17:00:00+02:00"),
            Decimal("164.95"),
            id="E11-missing-currency-day",
        ),
        pytest.param(
            csv_query("JPY", "PLN", "2025-04-10T14:00:00+09:00", TOKYO),
            Decimal("0.0259139"),
            id="E12-cross-common-date",
        ),
        pytest.param(
            csv_query("EUR", "USD", "2025-03-31T17:00:00+02:00"),
            None,
            id="E13-day-before-period",
        ),
        pytest.param(
            csv_query("EUR", "CHF", "2025-04-08T17:00:00+02:00"),
            None,
            id="E14-unpublished-currency",
        ),
        pytest.param(
            csv_query("GBP", "PLN", "2025-04-08T17:00:00+02:00"),
            Decimal("5.16672"),
            id="E15-no-intermediate-rounding",
        ),
        pytest.param(
            csv_query("EUR", "USD", "2025-05-01T09:00:00+02:00"),
            None,
            id="E16-day-after-period",
        ),
        pytest.param(
            csv_query("EUR", "USD", "2025-04-30T21:00:00-04:00", NEW_YORK),
            Decimal("1.0596"),
            id="E17-last-day-entity-time",
        ),
        pytest.param(
            csv_query("EUR", "USD", "2025-04-01T17:00:00+02:00", known="2025-04-01T13:59:59Z"),
            None,
            id="E23-nothing-known-yet",
        ),
        pytest.param(
            csv_query("EUR", "USD", "2025-04-14T01:00:00Z", NEW_YORK),
            Decimal("1.0744"),
            id="P1-at-offset-not-entity-offset",
        ),
        pytest.param(
            csv_query("EUR", "USD", "2025-04-01T07:00:00+09:00", TOKYO),
            Decimal("1.0801"),
            id="P2-first-day-entity-time",
        ),
        pytest.param(
            csv_query("EUR", "PLN", "2025-04-29T17:00:00+02:00"),
            Decimal("4.2909"),
            id="P3-correction-after-period",
        ),
        pytest.param(
            csv_query("USD", "PLN", "2025-04-09T17:00:00+02:00", known="2025-04-09T13:59:59Z"),
            Decimal("4.00205"),
            id="P4-cross-as-known-at",
        ),
        pytest.param(
            csv_query("USD", "USD", "2025-05-01T09:00:00+02:00"),
            Decimal("1"),
            id="P5-same-currency-outside-period",
        ),
        pytest.param(
            csv_query("CHF", "CHF", "2025-04-08T17:00:00+02:00"),
            Decimal("1"),
            id="P6-same-unpublished-currency",
        ),
        pytest.param(
            csv_query("CHF", "PLN", "2025-04-08T17:00:00+02:00"),
            None,
            id="P7-cross-unpublished-leg",
        ),
        pytest.param(
            csv_query("EUR", "USD", "0001-01-01T00:00:00Z", NEW_YORK),
            None,
            id="at-before-year-1-in-entity-time",
        ),
        pytest.param(
            csv_query("EUR", "USD", "9999-12-31T23:59:59-12:00"),
            None,
            id="at-after-year-9999-in-entity-time",
        ),
    ],
)
def test_resolves_rate_from_csv(rate_query: RateQuery, expected: Decimal | None):
    """R1-R13, A6. E ids are SPEC.md edge cases; P ids cover rules that no edge case exercises."""
    result = resolve_rate(CSV_PUBLICATIONS, rate_query)
    # Decimal("1") == 1, so compare the type too.
    assert (type(result), result) == (type(expected), expected)


@pytest.mark.parametrize(
    ("rate_query", "named_field"),
    [
        pytest.param(
            csv_query("EUR", "USD", "2025-04-08T12:00:00"),
            r"\bat\b",
            id="E18-naive-at",
        ),
        pytest.param(
            csv_query("EUR", "USD", "2025-04-09T17:00:00+02:00", known="2025-05-02T10:00:00"),
            r"\bas_known_at\b",
            id="E19-naive-as-known-at",
        ),
        pytest.param(
            csv_query("usd", "EUR", "2025-04-08T17:00:00+02:00"),
            r"\bfrom_ccy\b",
            id="E20-lower-case-from",
        ),
        pytest.param(
            csv_query("usd", "usd", "2025-04-08T17:00:00+02:00"),
            r"\b(from_ccy|to_ccy)\b",
            id="E20-lower-case-same",
        ),
        pytest.param(
            csv_query("EUR", "pln", "2025-04-08T17:00:00+02:00"),
            r"\bto_ccy\b",
            id="P8-lower-case-to",
        ),
        pytest.param(
            csv_query("USD", "USD", "2025-04-08T12:00:00"),
            r"\bat\b",
            id="P9-naive-at-same-currency",
        ),
        pytest.param(
            csv_query("US1", "EUR", "2025-04-08T17:00:00+02:00"),
            r"\bfrom_ccy\b",
            id="P10-digit-in-code",
        ),
        pytest.param(
            csv_query("USD\n", "EUR", "2025-04-08T17:00:00+02:00"),
            r"\bfrom_ccy\b",
            id="P11-trailing-newline",
        ),
    ],
)
def test_rejects_invalid_query(rate_query: RateQuery, named_field: str):
    """R14: an invalid query raises ValueError naming the bad field, even for same currency."""
    with pytest.raises(ValueError, match=named_field):
        resolve_rate(CSV_PUBLICATIONS, rate_query)


def test_publications_order_is_irrelevant_and_list_is_not_modified():
    """R7 and SPEC section 3: any list order works, and the caller's list is left alone."""
    newest_first = list(reversed(CSV_PUBLICATIONS))
    before = list(newest_first)
    result = resolve_rate(newest_first, csv_query("EUR", "PLN", "2025-04-30T17:00:00+02:00"))
    assert result == Decimal("4.3096")
    assert newest_first == before


def test_cross_rate_without_common_fixing_date_is_none():
    """R12, R9: rates from two different fixing dates are never combined."""
    aaa = pub("AAA", "2", date(2025, 4, 8), "2025-04-08T14:00:00Z")
    bbb = pub("BBB", "3", date(2025, 4, 9), "2025-04-09T14:00:00Z")
    assert resolve_rate([aaa, bbb], query("AAA", "BBB", "2025-04-09T17:00:00+02:00")) is None


def test_published_rate_is_not_rounded():
    """R3, R11: EUR to X is the published rate, even with more than 6 significant digits."""
    idr = pub("IDR", "18512.345", date(2025, 4, 8), "2025-04-08T14:00:00Z")
    result = resolve_rate([idr], query("EUR", "IDR", "2025-04-08T17:00:00+02:00"))
    assert result == Decimal("18512.345")


def test_ties_round_half_even():
    """A2: pins an assumption, not a decided requirement.

    The exact cross rate is 1.000005, a tie at 6 significant digits. Half-even gives 1.00000
    and half-up gives 1.00001.
    """
    aaa = pub("AAA", "2", date(2025, 4, 8), "2025-04-08T14:00:00Z")
    bbb = pub("BBB", "2.00001", date(2025, 4, 8), "2025-04-08T14:00:00Z")
    result = resolve_rate([aaa, bbb], query("AAA", "BBB", "2025-04-08T17:00:00+02:00"))
    assert result == Decimal("1.00000")


def test_unknown_entity_timezone_raises_zoneinfo_error():
    """SPEC section 3: an invalid entity_tz lets the zoneinfo error through."""
    with pytest.raises(ZoneInfoNotFoundError):
        resolve_rate(
            CSV_PUBLICATIONS, csv_query("EUR", "USD", "2025-04-08T17:00:00+02:00", "Mars/Base")
        )


def test_day_before_period_is_none_even_with_a_rate():
    """R13: rates.csv has no March rows, so E13 alone does not exercise the lower bound."""
    usd = pub("USD", "1.08", date(2025, 3, 31), "2025-03-31T14:00:00Z")
    assert resolve_rate([usd], query("EUR", "USD", "2025-03-31T17:00:00+02:00")) is None


def test_covered_period_constants():
    """R13 and SPEC section 3: the covered period is two named, inclusive dates."""
    assert rates.COVERED_FROM == date(2025, 4, 1)
    assert rates.COVERED_TO == date(2025, 4, 30)
