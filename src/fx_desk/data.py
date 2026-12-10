import csv
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from fx_desk.rates import RatePublication

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@dataclass(frozen=True)
class Entity:
    id: str
    name: str
    country: str
    timezone: str
    currency: str


@dataclass(frozen=True)
class Transaction:
    id: str
    entity_id: str
    amount: Decimal
    currency: str
    booked_at: datetime
    description: str


@dataclass(frozen=True)
class Store:
    publications: list[RatePublication]
    entities: dict[str, Entity]
    transactions: list[Transaction]


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def load_store(data_dir: Path = DATA_DIR) -> Store:
    publications = [
        RatePublication(
            quote_ccy=row["quote_ccy"],
            rate=Decimal(row["rate"]),
            fixing_date=date.fromisoformat(row["fixing_date"]),
            published_at=datetime.fromisoformat(row["published_at"]),
        )
        for row in _rows(data_dir / "rates.csv")
    ]
    entities = {row["id"]: Entity(**row) for row in _rows(data_dir / "entities.csv")}
    transactions = [
        Transaction(
            id=row["id"],
            entity_id=row["entity_id"],
            amount=Decimal(row["amount"]),
            currency=row["currency"],
            booked_at=datetime.fromisoformat(row["booked_at"]),
            description=row["description"],
        )
        for row in _rows(data_dir / "transactions.csv")
    ]
    return Store(publications=publications, entities=entities, transactions=transactions)
