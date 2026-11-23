# Macro database

FRED/ALFRED 数据库迁移、种子和业务清洗文件。完整抓取、清洗、增量和故障处理说明见：

- `../docs/FRED_PIPELINE_RUNBOOK.md`

执行顺序：

1. `migrations/001_create_fred_schema.sql`
2. `seeds/001_fred_core_series.sql`
3. `migrations/002_create_macro_business_tables.sql`
4. `transforms/001...007`
5. `migrations/003_create_federal_reserve_schema.sql`

美联储官网原始层包括：`fed_fomc_meeting`、`fed_economic_projection`、`fed_speech`、`fed_event_calendar`。每个 Spider 只写一张表。

## Federal Reserve business layer

After the four Federal Reserve raw spiders finish, run:

```bash
mysql macro_data < migrations/004_create_fed_cycle_business_tables.sql
mysql macro_data < transforms/008_refresh_fed_cycle_business_tables.sql
```

Business tables:

- `fed_policy_stance`: meeting-level rate action and quantitative stance proxy. Future meetings remain `unknown`.
- `fed_rate_projection`: SEP median macro/rate projections, revisions, and projected rate path.
- `fed_speech_signal`: deterministic keyword-based hawkish/dovish signal; use `policy_relevance` and `confidence` when consuming it.
- `fed_policy_risk_window`: classified future Fed events and asset-impact risk windows.

For daily incremental refresh, call:

```sql
CALL refresh_fed_cycle_business_tables(DATE_SUB(CURDATE(), INTERVAL 2 YEAR), CURDATE());
```

The refresh is idempotent (`INSERT ... ON DUPLICATE KEY UPDATE`). Speech classification is a rules-based signal, not an LLM judgment. `fed_policy_stance` currently uses rates and market data because the raw meeting table stores meeting metadata/links rather than full statement text.

## U.S. Treasury Fiscal Data raw layer

Run `migrations/005_create_treasury_schema.sql`, then use the four linked Maxcrawler spiders documented in `../crawler/maxcrawler/docs/treasury_spiders.md`. The source files live in this repository; `/Users/stephen/maxcrawler` only contains symbolic links.

## U.S. Treasury business layer

After the four Treasury raw spiders finish, run:

```bash
mysql macro_data < migrations/006_create_treasury_business_tables.sql
mysql macro_data < transforms/009_refresh_treasury_business_tables.sql
```

Business tables:

- `treasury_liquidity`: daily TGA balance/change, deposits and withdrawals, marketable debt net issuance, and Treasury liquidity injection/drain signal.
- `treasury_auction_signal`: auction-level bid-to-cover, bidder allocation, rolling relative strength score, and long-duration classification.
- `treasury_funding_pressure`: weekly TGA change, bill/note/bond financing, long-duration auction supply, and composite funding pressure.

For daily incremental refresh, call:

```sql
CALL refresh_treasury_business_tables(DATE_SUB(CURDATE(), INTERVAL 2 YEAR));
```

The procedure is idempotent (`INSERT ... ON DUPLICATE KEY UPDATE`). A full refresh can be run with `CALL refresh_treasury_business_tables('1900-01-01');`.
