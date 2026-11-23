# 美国财政部 Fiscal Data 爬虫

官方 API：`https://api.fiscaldata.treasury.gov/services/api/fiscal_service/`，无需 API Key。

| Spider | 原始表 |
|---|---|
| `treasury_operating_cash_balance` | `treasury_operating_cash_balance` |
| `treasury_public_debt_transaction` | `treasury_public_debt_transaction` |
| `treasury_security_auction` | `treasury_security_auction` |
| `treasury_upcoming_auction` | `treasury_upcoming_auction` |

默认 `mode=full`。前三个支持增量日期窗口：

```bash
scrapy crawl treasury_operating_cash_balance -a mode=incremental
scrapy crawl treasury_public_debt_transaction -a mode=incremental
scrapy crawl treasury_security_auction -a mode=incremental
scrapy crawl treasury_upcoming_auction -a mode=incremental
```

可传 `start_date`、`end_date`、`lookback_days`。所有写入均使用 `ON DUPLICATE KEY UPDATE`，可安全重跑。拍卖表保留关键结构化字段和完整 `raw_payload`，避免财政部增加字段时丢失原始信息。
