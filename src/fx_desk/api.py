from datetime import datetime
from decimal import ROUND_HALF_EVEN, Decimal
from functools import lru_cache
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime

from fx_desk import rates
from fx_desk.data import Store, load_store

GROUP_CURRENCY = "EUR"
CCY_PATTERN = r"^[A-Z]{3}$"
MINOR_UNITS = {"JPY": 0}

app = FastAPI(
    title="fx-desk",
    description="Converts Valmora Group transactions at the euro reference rate.",
)


@lru_cache
def get_store() -> Store:
    return load_store()


StoreDep = Annotated[Store, Depends(get_store)]


@app.exception_handler(NotImplementedError)
async def not_implemented(_: Request, __: NotImplementedError) -> JSONResponse:
    return JSONResponse(status_code=501, content={"detail": "resolve_rate is not implemented yet"})


def _round_money(amount: Decimal, currency: str) -> Decimal:
    exponent = Decimal(1).scaleb(-MINOR_UNITS.get(currency, 2))
    return amount.quantize(exponent, rounding=ROUND_HALF_EVEN)


def _rate(
    store: Store,
    from_ccy: str,
    to_ccy: str,
    at: datetime,
    entity_tz: str,
    as_known_at: datetime | None,
) -> Decimal | None:
    query = rates.RateQuery(
        from_ccy=from_ccy,
        to_ccy=to_ccy,
        at=at,
        entity_tz=entity_tz,
        as_known_at=as_known_at,
    )
    return rates.resolve_rate(store.publications, query)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/entities")
def list_entities(store: StoreDep) -> list[dict[str, str]]:
    return [vars(e) for e in store.entities.values()]


@app.get("/convert")
def convert(
    store: StoreDep,
    amount: Decimal,
    from_ccy: Annotated[str, Query(alias="from", pattern=CCY_PATTERN)],
    to_ccy: Annotated[str, Query(alias="to", pattern=CCY_PATTERN)],
    at: AwareDatetime,
    entity: str,
    as_known_at: AwareDatetime | None = None,
) -> dict:
    if entity not in store.entities:
        raise HTTPException(404, f"unknown entity {entity}")
    rate = _rate(store, from_ccy, to_ccy, at, store.entities[entity].timezone, as_known_at)
    if rate is None:
        raise HTTPException(422, f"no reference rate for {from_ccy}->{to_ccy} at {at.isoformat()}")
    return {
        "amount": str(amount),
        "from": from_ccy,
        "to": to_ccy,
        "rate": str(rate),
        "converted": str(_round_money(amount * rate, to_ccy)),
    }


@app.get("/entities/{entity_id}/report")
def monthly_report(
    store: StoreDep,
    entity_id: str,
    month: Annotated[str, Query(pattern=r"^\d{4}-\d{2}$")],
    currency: Annotated[str, Query(pattern=CCY_PATTERN)] = GROUP_CURRENCY,
    as_known_at: AwareDatetime | None = None,
) -> dict:
    """Transactions booked by an entity in a month, converted into `currency`.

    Month-end close runs this with `currency=EUR`; auditors re-run it later with
    `as_known_at` set to the close timestamp to reproduce the original figures.
    """
    entity = store.entities.get(entity_id)
    if entity is None:
        raise HTTPException(404, f"unknown entity {entity_id}")

    lines = []
    total = Decimal(0)
    missing = 0
    for txn in store.transactions:
        local_month = txn.booked_at.astimezone(ZoneInfo(entity.timezone)).strftime("%Y-%m")
        if txn.entity_id != entity_id or local_month != month:
            continue
        rate = _rate(store, txn.currency, currency, txn.booked_at, entity.timezone, as_known_at)
        converted = None if rate is None else _round_money(txn.amount * rate, currency)
        if converted is None:
            missing += 1
        else:
            total += converted
        lines.append(
            {
                "id": txn.id,
                "booked_at": txn.booked_at.isoformat(),
                "description": txn.description,
                "amount": str(txn.amount),
                "currency": txn.currency,
                "rate": None if rate is None else str(rate),
                "converted": None if converted is None else str(converted),
            }
        )
    return {
        "entity": entity_id,
        "month": month,
        "currency": currency,
        "as_known_at": None if as_known_at is None else as_known_at.isoformat(),
        "lines": lines,
        "total": str(total),
        "lines_missing_rate": missing,
    }
