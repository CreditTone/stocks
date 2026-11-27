# Direct-to-business crawler architecture

The crawler has no raw landing layer. API responses are parsed and normalized in
Python, then idempotently written to business tables in the same item transaction.

```text
API -> Spider parser -> Python business processor -> parameterized UPSERT -> business table
```

There is no `BUSINESS_SQL_JOBS`, packaged transform SQL, `close_spider` refresh,
stored procedure, or `raw_payload` archive.

## Active outputs

| Spider | Direct business output |
|---|---|
| `fred_economic_observation_current` | six `macro_*` tables |
| `fred_economic_release_event` / Fed calendar | `fed_policy_risk_window` |
| `fed_fomc_meeting` | `fed_policy_stance` |
| `fed_economic_projection` | `fed_rate_projection` |
| `fed_speech` | `fed_speech_signal` |
| Treasury cash/debt/auction | Treasury business tables |
| two CFTC spiders | positions, extremes, flow signals, 4/13/26-week trends and price confirmation |
| `market_price_daily` | normalized daily bars plus affected CFTC price confirmation rows |
| `sec_company_fact` | standardized SEC metrics and company signals |

## Retired raw-only spiders

These names remain discoverable so old ScrapydWeb schedules fail harmlessly with a
clear warning, but they make no requests and write no rows:

- `fred_economic_series`
- `fred_economic_observation_vintage`
- `sec_company_reference`
- `sec_company_submission`
- `treasury_upcoming_auction` (pending a normalized future-supply schema)

## Database files

`database/migrations/*.sql` remain schema migrations only. They are never opened or
executed by a spider. Existing raw tables may be retained temporarily for rollback;
version 2 crawlers do not write them.

## Required migration

Apply `database/migrations/020_direct_business_treasury_detail.sql` and `database/migrations/021_remove_market_price_raw_payload.sql` before deploying version 2.0. It adds daily issuance/redemption components required for idempotent weekly Treasury funding-pressure calculations.

## CFTC recalculation behavior

Every CFTC position item recalculates its 4/13/26-week trend and the matching price-position signal. Every daily market bar also recalculates CFTC report dates for the same asset that fall within the bar's seven-day matching window. This makes either crawler order converge to the same business result.
