# 美国衰退/系统性风险输入数据

## 先执行迁移

```bash
mysql --defaults-extra-file=/root/.my-macro.cnf macro_data \
  < database/migrations/023_create_recession_risk_inputs.sql
```

迁移只新增：

- `risk_indicator_observation_current`：当前可用宏观观测值；
- `risk_indicator_observation_vintage`：ALFRED历史修订区间，用于无未来函数回测。

不会修改现有6张宏观业务表。

## FRED 当前数据

默认系列已从33个扩展到50个，新增：

`DFEDTARU,WALCL,BAMLH0A3HYC,BUSLOANS,DRTSCILM,DRTSCIS,ICSA,IC4WSA,CCSA,SAHMREALTIME,TEMPHELPS,RRSFS,PCEC96,HOUST,PERMIT,GDPC1,CFNAI`

首次补全：

```bash
scrapy crawl fred_economic_observation_current -a mode=full
```

每日增量（回看45天可覆盖大多数周/月度修订）：

```bash
scrapy crawl fred_economic_observation_current \
  -a mode=incremental -a lookback_days=45
```

Spider仍会更新已有宏观业务表；所有50个系列同时幂等写入风险输入表。

## ALFRED修订历史

首次全量建议单独运行，数据量较大：

```bash
scrapy crawl fred_economic_observation_vintage -a mode=full
```

每日只抓最近45天发布/修订版本：

```bash
scrapy crawl fred_economic_observation_vintage \
  -a mode=incremental -a lookback_days=45
```

日度市场利率、收益率和信用利差会主动跳过，避免FRED vintage-date上限导致HTTP 400；月度、季度和具有修订价值的周度宏观数据会保存。

## SEC AI公司

默认SEC公司集合已额外加入 `ORCL`，覆盖：MSFT、GOOGL、AMZN、META、NVDA、AVGO、ORCL、AMD。

```bash
scrapy crawl sec_company_fact -a mode=incremental -a lookback_days=30
```

当前可获得标准化财务事实；未来资本开支指引、AI需求文字和分析师一致预期仍需独立数据源/Spider。
