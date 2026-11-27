# Recession and systemic-risk input spiders

All four spiders normalize directly into one business table each. Apply database migrations `024` through `027` before deploying crawler package `2.2.0`.

| Spider | Business table | Recommended arguments |
|---|---|---|
| `cboe_volatility_index_daily` | `market_volatility_daily` | daily: `mode=incremental`, `lookback_days=7` |
| `us_bankruptcy_statistics` | `us_bankruptcy_statistics` | weekly: `mode=incremental`, `lookback_days=180` |
| `shiller_market_valuation` | `shiller_market_valuation` | monthly: `mode=incremental`, `lookback_days=550` |
| `sec_company_guidance` | `sec_company_guidance` | daily: `mode=incremental`, `lookback_days=45` |

The bankruptcy source is quarterly and the Shiller source is monthly, so daily runs are unnecessary. All writes are idempotent.

`sec_company_guidance` defaults to MSFT, GOOGL, AMZN, META, NVDA, AVGO, ORCL and AMD and reads 8-K, 10-Q and 10-K filings. It requires `SEC_USER_AGENT`. It stores source excerpts and conservative keyword-based direction labels; these are auditable heuristic extractions, not AI-generated management-guidance facts.

```bash
scrapy crawl cboe_volatility_index_daily -a mode=incremental -a lookback_days=7
scrapy crawl us_bankruptcy_statistics -a mode=incremental -a lookback_days=180
scrapy crawl shiller_market_valuation -a mode=incremental -a lookback_days=550
scrapy crawl sec_company_guidance -a mode=incremental -a lookback_days=45
```

The Yale Shiller endpoint must be checked through `source_updated_at`; stale source data must be shown as stale rather than treated as a current valuation observation.
