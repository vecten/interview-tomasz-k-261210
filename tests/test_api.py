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
