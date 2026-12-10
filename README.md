# fx-desk – Technical Assessment

You have about **20 minutes**. We're watching **how you work**, not just the
result. Use whatever AI coding tools you normally use, talk through your
thinking, and ask questions. It's fine not to finish.

## The story

**Valmora Group** is a holding company with five subsidiaries: Poland, Germany,
the UK, the US and Japan. Each subsidiary books its transactions in whatever
currency it was invoiced in. The group reports in **EUR**. The Polish entity also
files statutory reports in **PLN**.

**fx-desk** is the small internal service the finance team uses to convert those
transactions at the official euro reference rate. Two kinds of people use it:

- **Finance**, at month-end close, to produce each subsidiary's converted report.
- **Auditors**, months later, to re-run a past report and check that it matches
  what finance submitted.

Rates come from a reference-rate feed. The feed is modelled on the European
Central Bank's daily euro reference rates. It publishes once per business day,
in the afternoon, Central European Time. Every rate is quoted against the euro,
and published rates are occasionally corrected.

## Setup (~2 min)

Prerequisites: [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 for you).

    make install
    make test
    make dev        # API on http://localhost:8000, docs at /docs

The data in `data/` is a month of illustrative April 2025 rates, five entities
and a handful of transactions. Try:

    curl 'localhost:8000/entities/valmora-jp/report?month=2025-04'

It answers `501` until you've done the task.

## The task

Open `src/fx_desk/rates.py` and implement `resolve_rate`. The interviewer will
tell you what it needs to do. Five tests are in `tests/test_rates.py`. They may
not be complete. Add the ones you think are missing.

    uv run pytest tests/test_rates.py

## Layout

| Path | What lives there |
|---|---|
| `src/fx_desk/rates.py` | The rate model and `resolve_rate`. **Start here.** |
| `src/fx_desk/api.py` | FastAPI app: `/entities`, `/convert`, `/entities/{id}/report`. |
| `src/fx_desk/data.py` | Loads the CSV files in `data/` into memory. |
| `data/` | `rates.csv`, `entities.csv`, `transactions.csv`. |
| `tests/` | `test_rates.py` for the task, `test_api.py` for the API (uses a stub rate). |

## Glossary

- **Reference rate**: the official rate published by the feed for one currency
  on one business day, quoted as units of that currency per 1 EUR.
- **Fixing date**: the business day a published rate is for.
- **Correction**: the feed re-publishes a rate for a fixing date it already
  published, with a different value.
- **Entity**: one subsidiary. Each has its own timezone and home currency.
- **Month-end close**: when finance freezes a month's numbers and reports them
  to the group.
