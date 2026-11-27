# 美国财政部Spider

## Spider与业务表

- `treasury_operating_cash_balance` → `treasury_liquidity`
- `treasury_public_debt_transaction` → `treasury_liquidity`、`treasury_funding_pressure`
- `treasury_security_auction` → `treasury_auction_signal`、`treasury_funding_pressure`
- `treasury_upcoming_auction`已停用，不再写原始表。

债务Spider先在Python中按日期、券种和发行/赎回方向汇总，再写入业务表，避免同日多条财政部记录相互覆盖。周度融资压力由Python根据TGA、国债净发行和长久期供给重新计算。

不保存原始JSON，不依赖存储过程或运行时SQL文件。部署前需执行`database/migrations/020_direct_business_treasury_detail.sql`。

## 真增量参数

```bash
scrapy crawl treasury_operating_cash_balance -a mode=incremental
scrapy crawl treasury_public_debt_transaction -a mode=incremental
scrapy crawl treasury_security_auction -a mode=incremental
```

默认回看窗口：

- TGA现金余额：7天；
- 公共债务交易：7天；
- 国债拍卖：14天。

Spider会把`record_date`或`auction_date`的`gte/lte`过滤条件直接传给Fiscal Data API，而不是先抓约130页历史记录再在本地过滤。可用`lookback_days`、`start_date`、`end_date`覆盖默认窗口。
