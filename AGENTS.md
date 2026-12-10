# fx-desk – agent instructions

A small FastAPI service that converts Valmora Group subsidiaries' transactions
at the euro reference rate. Data is loaded from CSV files into memory at startup;
there is no database.

## Layout

| Path | What lives there |
|---|---|
| `src/fx_desk/rates.py` | `RatePublication`, `RateQuery` and `resolve_rate`. |
| `src/fx_desk/api.py` | FastAPI routes. Calls `rates.resolve_rate` for every conversion. |
| `src/fx_desk/data.py` | CSV loaders and the in-memory `Store`. |
| `data/` | Rates (one row per publication, corrections included), entities, transactions. |
| `tests/` | pytest. `test_api.py` replaces `resolve_rate` with a stub. |

## Commands

    make install    # uv sync
    make test       # pytest
    make lint       # ruff check + ruff format --check
    make format     # ruff fix + format
    make dev        # uvicorn on :8000

## Conventions

- Money and rates are `Decimal`, never `float`.
- Datetimes are timezone-aware.
- Rates are quoted as units of the quote currency per 1 EUR.
