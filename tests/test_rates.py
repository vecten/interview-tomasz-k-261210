from datetime import date, datetime
from decimal import Decimal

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
