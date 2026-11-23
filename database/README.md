# Macro database

FRED/ALFRED 数据库迁移、种子和业务清洗文件。完整抓取、清洗、增量和故障处理说明见：

- `../docs/FRED_PIPELINE_RUNBOOK.md`

执行顺序：

1. `migrations/001_create_fred_schema.sql`
2. `seeds/001_fred_core_series.sql`
3. `migrations/002_create_macro_business_tables.sql`
4. `transforms/001...007`
