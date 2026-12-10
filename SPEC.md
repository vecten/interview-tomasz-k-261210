# SPEC: `resolve_rate`

Source of truth: `README.md` (there is no `TASK.md`). The README says "The interviewer
will tell you what it needs to do", and that explanation is not recorded in the repo.
So this spec separates two things:

- **Requirements (R)** are backed by something in the repo, or by a decision made after the
  first draft. The source is cited in brackets.
- **Assumptions (A)** are our reading where the repo is silent. Only A2 and A6 are left, and
  neither changes a result for the current data.

The existing tests do not check R8 to R10 or R12 to R15, and only partly check R11, so these
need new tests.

## 1. Goal

Implement `resolve_rate` in `src/fx_desk/rates.py` so that finance can convert transactions
at the euro reference rate and auditors can reproduce a past report. Make the API reject
invalid input (R15). Add the missing tests to `tests/test_rates.py` and `tests/test_api.py`.

## 2. Requirements

- **R1 Direction.** Return how many units of `to_ccy` one unit of `from_ccy` is worth, as a
  `Decimal`. [`resolve_rate` docstring; `api.py` computes `amount * rate`; AGENTS.md:
  `Decimal`, never `float`]
- **R2 Same currency.** If `from_ccy == to_ccy`, return 1. This includes EUR to EUR, which
  has no publication. [`test_same_currency_is_one`; DE-0001 is EUR reported in EUR]
- **R3 EUR to X.** Return the published rate. [`RatePublication` docstring;
  `test_eur_to_usd_on_a_fixing_day`]
- **R4 X to EUR.** Return the inverse of the published rate, rounded. For 1.0713 the result
  is exactly `Decimal("0.933445")`. [`test_usd_to_eur_is_the_inverse`] Rounding follows R11.
- **R5 X to Y, neither EUR.** Derive the rate through EUR: `rate(Y) / rate(X)`. [README:
  "Every rate is quoted against the euro"; the Polish entity reports in PLN and has USD
  transactions PL-0002 and PL-0003]
- **R6 Days without a fixing.** Use the most recent earlier fixing date, never a later one.
  [`test_saturday_uses_fridays_rate`; `rates.csv` has no rows for weekends or for 18 and
  21 April]
- **R7 Corrections.** Among publications for the same currency and fixing date, the one with
  the latest `published_at` wins, whatever the list order. With `as_known_at=None` this
  includes corrections published after `at`. [README glossary;
  `test_correction_replaces_original`, where the correction is listed first and published
  the day after `at`]
- **R8 `as_known_at`.** When set, use only publications with `published_at <= as_known_at`,
  both when choosing the fixing date and when choosing between original and correction. A
  publication made exactly at `as_known_at` counts as known. [README: auditors re-run a past
  report; `monthly_report` docstring: "to reproduce the original figures". The `<=` boundary
  was decided 2026-12-10, was A3]
- **R9 No rate.** For a valid query (R14), return `None` when no usable publication exists. Do
  not raise. [return type `Decimal | None`; `/convert` turns `None` into 422 and the report
  counts `lines_missing_rate`]
- **R10 Which day's rate.** Use the rate for the calendar date of `at` in `entity_tz`, even if
  that rate was published later than `at`. If that date has no fixing, R6 applies. If
  `as_known_at` is set, R8 still applies. [Decided 2026-12-10, was A1. Consistent with
  `RateQuery` carrying `entity_tz` and with the report assigning months by entity-local date]
- **R11 Rounding.** Compute inverse and cross rates at full `Decimal` precision and round
  once, as the last step, to 6 significant digits. Never round an intermediate value, such
  as the inverse inside a cross rate. EUR to X is the published rate (R3) and needs no
  rounding. [Decided 2026-12-10, was A2. `test_usd_to_eur_is_the_inverse` expects the rate
  itself to be rounded] Rounding of the converted amount stays in `api.py`.
- **R12 Cross rates use one fixing date.** For X to Y, neither EUR, use the latest fixing date
  on or before the date from R10 on which both currencies have a rate. Never combine rates
  from two dates. With `as_known_at` set, only publications allowed by R8 count. If there is
  no such date, return `None` (R9). [Decided 2026-12-10, was A4]
- **R13 April 2025 only.** If the calendar date of `at` in `entity_tz` is outside 1 to 30 April
  2025, return `None`, so a later query never reuses the 30 April rate. The limit applies to
  `at`, not to `as_known_at` or `published_at`, which can be later (the PLN correction of
  6 May still counts). R2 comes first: same currency is 1 on any date. [Decided 2026-12-10,
  was A5. All rates and transactions in `data/` are for April 2025]
- **R14 `resolve_rate` validates the query.** Before anything else, including R2, raise
  `ValueError` naming the bad field if:
  - `at`, or `as_known_at` when set, has no timezone (`utcoffset()` is `None`);
  - `from_ccy` or `to_ccy` is not three upper-case letters (`[A-Z]{3}`).

  Reject bad values, do not fix them: no upper-casing and no default timezone. [Decided
  2026-12-10, was A7. AGENTS.md: "Datetimes are timezone-aware"]
- **R15 The API rejects the same inputs with 422.** This covers `from`, `to`, `at` and
  `as_known_at` on `/convert`, and `currency` and `as_known_at` on `/entities/{id}/report`.
  Without it, the `ValueError` from R14 would reach the client as a 500. [Follows from R14]

## 3. Public interfaces

The signature is unchanged, in `src/fx_desk/rates.py`. `api.py` calls it as
`rates.resolve_rate(store.publications, query)`.

```python
def resolve_rate(publications: list[RatePublication], query: RateQuery) -> Decimal | None: ...
```

- `RatePublication` and `RateQuery` keep their current fields.
- The R13 period is two named constants in `rates.py`, so adding a month is a one-line change:
  `COVERED_FROM = date(2025, 4, 1)` and `COVERED_TO = date(2025, 4, 30)`, both inclusive.
- `publications` can be in any order and must not be modified. The API passes one cached
  list to every call.
- Raises `ValueError` for an invalid query (R14). An invalid `entity_tz` lets the `zoneinfo`
  error through.
- Private helpers in `rates.py` are fine. No new modules or dependencies.

In `src/fx_desk/api.py`, only the parameter types change (R15). FastAPI then returns the 422
itself. Checked with the installed FastAPI 0.166.0 and Pydantic 2.14.4:

- datetimes: `pydantic.AwareDatetime` instead of `datetime`;
- currencies: `Query(pattern=r"^[A-Z]{3}$")`, keeping the `from` and `to` aliases.

## 4. Edge cases

The values come from `data/rates.csv`. "Wrong" is what a plausible mistake, or the other
reading of an assumption, would return.

| # | Case | Expected | Wrong | Basis |
|---|---|---|---|---|
| E1 | EUR to USD, Easter Monday `2025-04-21T09:30+02:00`, Berlin | `1.0803` (17 April) | `None` | R6 |
| E2 | EUR to PLN, `2025-04-30T17:00+02:00`, Warsaw. The correction for 29 April was published on 6 May | `4.3096` (30 April) | `4.2909`, from picking the latest `published_at` overall | R6, R7 |
| E3 | EUR to PLN for 29 April, `as_known_at=2025-05-02T12:00+02:00` | `4.3029` (original) | `4.2909` | R8 |
| E4 | EUR to USD for 9 April, `as_known_at=2025-04-09T13:59:59Z` (before that day's publication) | `1.0713` (8 April) | `None` or `1.0717` | R8 |
| E5 | EUR to USD for 9 April, `as_known_at=2025-04-10T08:15:00Z` (exactly when the correction was published) | `1.0726` | `1.0717`, from using `<` | R8 |
| E6 | USD to PLN, `2025-04-08T17:00+02:00`, Warsaw | `4.00205` | `4.002054` (6 decimal places) | R5, R11 |
| E7 | JPY to EUR, `2025-04-04T10:00+09:00`, Tokyo (JP-0001) | `0.00614477` | `0.006145` (6 decimal places) | R10, R11 |
| E8 | EUR to USD, `2025-04-09T09:00+02:00`, Warsaw, before that day's rate is published | `1.0726` (9 April) | `1.0713` (8 April) | R10 |
| E9 | EUR to USD, `2025-04-13T21:00-04:00`, New York (Sunday there, Monday in UTC; US-0003) | `1.0744` (11 April) | `1.0767` (14 April, from the UTC date) | R10 |
| E10 | EUR to JPY, `2025-04-14T07:30+09:00`, Tokyo (Monday there, Sunday in UTC; JP-0003) | `165.53` (14 April) | `166.45` (11 April, from the UTC date) | R10 |
| E11 | EUR to JPY, `2025-04-10T17:00+02:00`. JPY has no row for 10 April, the other currencies do | `164.95` (9 April) | `None` | R6 |
| E12 | JPY to PLN, `2025-04-10T14:00+09:00`, Tokyo. PLN has a 10 April row, JPY does not | `0.0259139` (both 9 April) | `0.0258448` (JPY 9 April, PLN 10 April) | R12 |
| E13 | EUR to USD, `2025-03-31T17:00+02:00`, the day before the covered period | `None` | error | R13 |
| E14 | EUR to CHF, a currency that is never published | `None` | error | R9 |
| E15 | GBP to PLN, `2025-04-08T17:00+02:00`, Warsaw | `5.16672` | `5.16675`, from rounding the inverse before multiplying | R5, R11 |
| E16 | EUR to USD, `2025-05-01T09:00+02:00`, Warsaw, the day after the covered period | `None` | `1.0596`, the 30 April rate | R13 |
| E17 | EUR to USD, `2025-04-30T21:00-04:00`, New York (30 April there, 1 May in UTC) | `1.0596` | `None`, from checking the UTC date | R10, R13 |
| E18 | EUR to USD, `at=2025-04-08T12:00:00` with no timezone | `ValueError` | `1.0713`, using the server's timezone | R14 |
| E19 | EUR to USD for 9 April, `as_known_at=2025-05-02T10:00:00` with no timezone | `ValueError` | `TypeError` from the comparison | R14 |
| E20 | `usd` to EUR, and `usd` to `usd`, on 8 April | `ValueError` for both | `None` and 1 | R14 |
| E21 | `/convert` with `from=usd`, with `at` without a timezone, and with `as_known_at` without a timezone | 422 each | 500 | R15 |
| E22 | `/entities/valmora-pl/report?month=2025-04` with `currency=eur`, and with `as_known_at` without a timezone | 422 each | 500 | R15 |
| E23 | EUR to USD, `2025-04-01T17:00+02:00`, Warsaw, `as_known_at=2025-04-01T13:59:59Z` (inside the covered period, but nothing is published yet) | `None` | error | R8, R9 |

## 5. Acceptance criteria

1. The five existing tests in `tests/test_rates.py` pass unmodified. They currently fail
   with `NotImplementedError`.
2. New tests in `tests/test_rates.py` cover E2 to E6, E8 to E10, E12 to E20 and E23. Add E1,
   E7 and E11 if time allows. Write them as one parametrized test for the rates and one for the
   `ValueError` cases, using `load_store().publications`, because the expected values come from
   `rates.csv`.
3. The existing tests in `tests/test_api.py` pass unmodified. New tests there cover E21 and E22.
4. These commands succeed:

       uv run pytest tests/test_rates.py
       make test
       make lint

5. Manual check with `make dev`. These two totals depend on R10:

   | Request | Expected `total` |
   |---|---|
   | `/entities/valmora-pl/report?month=2025-04` | `33827.35` |
   | the same with `&as_known_at=2025-05-02T10:00:00Z` | `33764.76` |

   Only PL-0004 differs between the two (22442.81 and 22380.22), because of the PLN
   correction published on 6 May.

   `/convert` for EUR to USD at `2025-05-01T09:00:00Z` answers 422 (R13).

Test data warning: the test fixture `usd_fri` uses 1.0794 for 11 April, while `rates.csv`
has 1.0744. Do not mix fixture values with CSV values.

## 6. Assumptions

- **A1** Confirmed on 2026-12-10 and moved to R10. The number is not reused.
- **A2 Ties round half-even.** The rest of A2 was decided on 2026-12-10 and moved to R11.
  Half-even matches `_round_money` in `api.py`. Half-up gives the same result for every
  inverse and cross rate in `rates.csv`.
- **A3** Confirmed on 2026-12-10 and moved to R8. The number is not reused.
- **A4** Confirmed on 2026-12-10 and moved to R12. The number is not reused.
- **A5** Replaced on 2026-12-10 by R13. The number is not reused.
- **A6 Same currency needs no data.** R2 applies even to a currency that is never published
  (CHF to CHF is 1).
- **A7** Replaced on 2026-12-10 by R14 and R15. The number is not reused.

## 7. Out of scope

- Changes to `data.py` or the CSV files, and changes to `api.py` beyond R15. The CSV values are
  not validated. Today they are all timezone-aware and upper case.
- Rejecting a report for a month outside April 2025. `resolve_rate` returns `None`, so
  `/convert` answers 422. `/entities/{id}/report` answers 200 with no lines and a total of 0,
  because there are no transactions in other months.
- Fetching rates from a live feed, a holiday calendar, or caching and indexing.
- Two publications with the same currency, fixing date and `published_at`. The data has none.
- Rounding of converted amounts, which `api.py` already does.

## 8. Open questions

One is left, with the default we build if there is no answer.

1. **Without `as_known_at`, should a report for a closed month pick up later corrections?**
   Default: yes, as the existing correction test requires (R7). Auditors must pass
   `as_known_at` to get the original figures.
