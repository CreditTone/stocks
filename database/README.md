# Macro database

> **2026-11-25 架构变更**：日常业务表刷新已经迁移到 `crawler/stocks_crawler/processors` 和打包的 `business_sql`。Spider 结束时由 Python 执行普通幂等 SQL；网站刷新不再调用存储过程。`database/transforms` 仅暂留作结果对照和回滚，不再是部署或定时任务步骤。详见 `../docs/CRAWLER_DIRECT_BUSINESS_REFACTOR.md`。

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

## CFTC Commitments of Traders raw layer

Run:

```bash
mysql macro_data < migrations/007_create_cftc_schema.sql
```

Core raw tables:

- `cftc_tff_position`: Traders in Financial Futures positions for rates, Treasury futures, currencies, equity indexes and volatility products.
- `cftc_disaggregated_position`: disaggregated positions for energy, metals and agricultural commodities.

Both hot tables retain normalized CFTC participant-category positions, weekly changes, percentages of open interest and trader counts. Complete source rows are stored in `cftc_tff_position_raw` and `cftc_disaggregated_position_raw` as compressed payloads. Each Spider idempotently updates its hot table and matching raw archive.

## CFTC positioning business layer

After the two CFTC raw spiders finish, create and refresh the business layer:

```bash
mysql macro_data < migrations/008_create_cftc_business_tables.sql
mysql macro_data < seeds/002_cftc_contract_reference.sql
mysql macro_data < transforms/010_refresh_cftc_business_tables.sql
mysql macro_data -e "CALL refresh_cftc_business_tables('1900-01-01');"
```

Business tables:

- `cftc_contract_reference`: standardized contract dictionary keyed by report family and CFTC contract code. Contract codes are used because market display names can change over time.
- `cftc_positioning`: participant-level weekly long, short, spreading, net position, weekly flow and open-interest ratios.
- `cftc_positioning_extreme`: rolling 52-week, 3-year and 5-year net-position percentile and Z-score. Minimum valid histories are 26, 104 and 208 observations respectively.
- `cftc_position_signal`: separate crowding and flow signals plus one prioritized position signal. Crowding uses the longest valid lookback; flow distinguishes position building, short covering and long liquidation.

The refresh procedure is idempotent (`INSERT ... ON DUPLICATE KEY UPDATE`). For a weekly incremental refresh, pass a recent start date; rolling calculations still read all persisted positioning history so the 5-year window remains correct:

```sql
CALL refresh_cftc_business_tables(DATE_SUB(CURDATE(), INTERVAL 6 MONTH));
```

Run the full refresh after changing the contract dictionary or signal rules. The CFTC release date is weekly, so the latest `report_date` normally trails the current date.

## SEC EDGAR raw layer

Run:

```bash
mysql macro_data < migrations/010_create_sec_edgar_schema.sql
```

Raw tables and their single owning spiders:

- `sec_company_reference` <- `sec_company_reference`
- `sec_company_submission` <- `sec_company_submission`
- `sec_company_fact` <- `sec_company_fact`

Set `SEC_USER_AGENT` to an identifiable requester string containing a contact email. Start with the reference spider, then run submission and company-fact spiders for an explicit ticker/CIK universe. Both data spiders use idempotent upserts and support `mode=full` or date-windowed `mode=incremental`.

## SEC EDGAR cycle-analysis business layer

After the Nasdaq-100 SEC raw spiders finish, create and refresh the standardized layer:

```bash
mysql macro_data < migrations/011_create_sec_cycle_business_tables.sql
mysql macro_data < seeds/004_sec_metric_mapping.sql
mysql macro_data < seeds/005_sec_company_industry_reference.sql
mysql macro_data < transforms/012_refresh_sec_cycle_business_tables.sql
mysql macro_data -e "CALL refresh_sec_cycle_business_tables('1900-01-01');"
```

Business tables:

- `sec_company_financial_metric`: canonical company-period XBRL metrics. Duplicate facts and alternative tags are resolved by mapping priority and latest filing; Q2/Q3/Q4 standalone flows are derived from YTD/annual values where needed.
- `sec_company_inventory_signal`: inventory growth, inventory/revenue, inventory composition and stocking/destocking signals.
- `sec_company_demand_signal`: revenue, receivables, contract-liability and remaining-performance-obligation demand proxies.
- `sec_capex_cycle_signal`: capex growth/acceleration, PP&E, operating cash flow and free cash flow cycle signals. The AI flags describe company exposure; XBRL capex is not assumed to be entirely AI spending.
- `sec_industry_cycle_signal`: calendar-quarter industry breadth and cycle phase based on company signals.

Supporting dictionaries are `sec_metric_mapping` and `sec_company_industry_reference`. RPO and contract liabilities are demand proxies rather than literal new orders. Incremental refreshes remain idempotent and should include enough lookback for amended filings:

```sql
CALL refresh_sec_cycle_business_tables(DATE_SUB(CURDATE(), INTERVAL 3 YEAR));
```
