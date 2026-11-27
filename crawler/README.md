# Atlas Stocks Crawler 2.0

独立Scrapy/Scrapyd项目，直接把数据标准化写入Atlas Cycle业务表，不依赖`maxcrawler`，不保留爬虫原始数据层。

```text
API → Spider解析 → Python业务处理器 → 参数化幂等UPSERT → 业务表
```

## 环境变量

- MySQL：`FRED_MYSQL_HOST`、`FRED_MYSQL_PORT`、`FRED_MYSQL_USER`、`FRED_MYSQL_PASSWORD`、`FRED_MYSQL_DBNAME`
- FRED：`FRED_API_KEY`
- SEC：`SEC_USER_AGENT`
- Alpaca：`ALPACA_API_KEY`、`ALPACA_SECRET_KEY`
- Twelve Data：`TWELVE_DATA_API_KEY`

## 本地检查

```bash
cd /Users/stephen/stocks/crawler
scrapy list
python -m compileall -q stocks_crawler
```

## 打包

```bash
./package.sh
```

`package.sh`会先清理旧build元数据，防止已删除模块残留在Egg中。当前产物：

```text
dist/stocks_crawler-2.0.0-py3.9.egg
```

## 数据流

- FRED当前值直接维护六张`macro_*`业务表；
- 美联储会议、点阵图、讲话、事件直接维护政策业务表；
- 财政部TGA、债务和拍卖直接维护流动性、拍卖和融资压力业务表；
- CFTC直接维护持仓、极值、资金流、4/13/26周趋势和价格确认；
- SEC Company Facts直接维护公司指标、库存、需求、资本开支及行业周期；
- Alpaca/Twelve Data日K直接写`market_price_daily`，并更新相关CFTC价格确认。

历史名称中仅用于原始落地的Spider仍可被Scrapyd发现，但会明确提示已停用且不会发送请求。

## 数据库变更

部署2.0前按顺序执行`database/migrations`。本次直接业务写入新增：

```text
database/migrations/020_direct_business_treasury_detail.sql
database/migrations/021_remove_market_price_raw_payload.sql
```

迁移SQL只用于部署建表或改表，Spider运行时不会读取或执行SQL文件。

## 生产日常任务（精简后）

日常只保留直接维护业务表的Spider。以下旧任务已经停用并从ScrapydWeb定时任务中删除：

- `fred_economic_series`
- `fred_economic_observation_vintage`
- `treasury_upcoming_auction`
- `sec_company_submission`
- `sec_company_reference`

旧Scrapyd项目`crawler`也已删除；生产项目使用`stocks_crawler`。财政部任务必须使用`mode=incremental`，`fed_speech`必须使用`mode=incremental`（默认30天）。

## 兼容性

业务写入使用MySQL 8别名UPSERT：

```sql
INSERT INTO t (...) VALUES (...) AS new
ON DUPLICATE KEY UPDATE col = new.col
```

不再使用已弃用的`VALUES(col)`。生产数据库要求MySQL 8.0.19或更高版本。
