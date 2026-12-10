from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from fx_desk import rates
from fx_desk.api import app


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(rates, "resolve_rate", lambda _pubs, _query: Decimal("4.2"))
    return TestClient(app)


def test_lists_entities(client: TestClient):
    ids = {e["id"] for e in client.get("/entities").json()}
    assert ids == {"valmora-pl", "valmora-de", "valmora-uk", "valmora-us", "valmora-jp"}


def test_convert_rounds_to_minor_units(client: TestClient):
    response = client.get(
        "/convert",
        params={
            "amount": "10.005",
            "from": "EUR",
            "to": "PLN",
            "at": "2025-04-08T12:00:00+02:00",
            "entity": "valmora-pl",
        },
    )
    assert response.status_code == 200
    assert response.json()["converted"] == "42.02"


def test_report_totals_converted_lines(client: TestClient):
    body = client.get("/entities/valmora-jp/report", params={"month": "2025-04"}).json()
    assert len(body["lines"]) == 4
    assert body["lines_missing_rate"] == 0
    assert Decimal(body["total"]) == sum(Decimal(line["converted"]) for line in body["lines"])


VALID_CONVERT = {
    "amount": "10",
    "from": "EUR",
    "to": "PLN",
    "at": "2025-04-08T12:00:00+02:00",
    "entity": "valmora-pl",
}


@pytest.mark.parametrize(
    ("param", "value"),
    [
        pytest.param("from", "usd", id="E21-from"),
        pytest.param("at", "2025-04-08T12:00:00", id="E21-at"),
        pytest.param("as_known_at", "2025-05-02T10:00:00", id="E21-as_known_at"),
        pytest.param("to", "pln", id="P14-to"),
    ],
)
def test_convert_rejects_invalid_input(client: TestClient, param: str, value: str):
    """R15: the 422 must point at the bad parameter, as a missing rate also answers 422."""
    response = client.get("/convert", params=VALID_CONVERT | {param: value})
    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["query", param]]


@pytest.mark.parametrize(
    ("param", "value"),
    [
        pytest.param("currency", "eur", id="E22-currency"),
        pytest.param("as_known_at", "2025-05-02T10:00:00", id="E22-as_known_at"),
    ],
)
def test_report_rejects_invalid_input(client: TestClient, param: str, value: str):
    """R15: the report rejects a lower-case currency and a naive as_known_at."""
    params = {"month": "2025-04", param: value}
    response = client.get("/entities/valmora-pl/report", params=params)
    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["query", param]]


@pytest.mark.parametrize(
    ("extra_params", "expected_total"),
    [
        pytest.param({}, Decimal("33827.35"), id="latest-rates"),
        pytest.param(
            {"as_known_at": "2025-05-02T10:00:00Z"}, Decimal("33764.76"), id="original-figures"
        ),
    ],
)
def test_report_total_with_real_rates(extra_params: dict[str, str], expected_total: Decimal):
    """SPEC section 5, R7, R8, R10: no stub, so the report uses resolve_rate and the CSV rates."""
    params = {"month": "2025-04"} | extra_params
    response = TestClient(app).get("/entities/valmora-pl/report", params=params)
    assert response.status_code == 200
    assert Decimal(response.json()["total"]) == expected_total
