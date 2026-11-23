# ALFRED历史版本抓取说明

## 基本信息

- 爬虫名称：`fred_economic_observation_vintage`
- 爬虫文件：`maxcrawler/spiders/FredEconomicObservationVintage.py`
- 目标表：`economic_observation_vintage`
- 核心接口：FRED API `https://api.stlouisfed.org/fred/`

## 抓取流程

1. 默认只读取具有历史修订分析价值的宏观 Series ID，也可通过 `-a series_ids=...` 指定。
2. 使用 `FRED_API_KEY` 请求 FRED/ALFRED JSON API。
3. 校验响应并转换缺失值、日期和数值字段。
4. 通过 `MysqlTwistedPipline` 执行幂等写入，仅写入 `economic_observation_vintage`。

## 当前策略

- 单并发，默认下载间隔1秒。
- 请求失败最多重试5次，关闭Cookie。
- 政府公开API默认直连，不配置代理中间件。
- MySQL默认连接本机 `macro_data`，可通过 `FRED_MYSQL_*` 环境变量覆盖。
- Spider只负责一张业务表，基础字典表由数据库迁移和种子脚本维护。

## 输出粒度

每个 item 对应目标表的一条待插入或待更新记录；最终输出包含业务定位字段和内部 `_sql` 写入指令。

## 失败情况

- 未设置 `FRED_API_KEY`：启动时直接失败并提示配置API Key。
- FRED返回空结果：记录 warning/error，不构造伪数据。
- HTTP失败：由Scrapy重试策略处理。
- MySQL写入失败：由 `MysqlTwistedPipline` 记录错误日志。

## 全量与增量模式

- 默认全量：`realtime_start=1776-07-04`、`realtime_end=9999-12-31`。
- 指定增量：`-a mode=incremental`，默认按实时版本日期回看30天。
- `observation_start` 默认仍为 `1900-01-01`，以免漏掉旧观察期的新修订。
- 可用 `lookback_days`、`realtime_start`、`realtime_end` 覆盖窗口。

```bash
scrapy crawl fred_economic_observation_vintage -a mode=incremental
scrapy crawl fred_economic_observation_vintage -a mode=incremental -a lookback_days=60
```


## 默认排除的日度市场系列

以下13个日度市场系列由 `economic_observation_current` 保存，不进入 Vintage 全量层：

```text
DFF
DGS2,DGS5,DGS10,DGS30
DFII5,DFII10,DFII30
T10Y2Y,T10Y3M
T5YIE,T10YIE,T5YIFR
```

原因：这些系列的全历史 ALFRED Vintage 日期超过 FRED JSON 接口单次允许的 2,000 个上限，而且属于高频市场数据，不具备与 CPI、非农等宏观初值/修订值相同的 Vintage 保存价值。

- 默认运行时主动跳过上述系列，并输出 INFO 说明。
- 通过 `-a series_ids=...` 显式指定时，Spider 输出 WARNING 并跳过，不再向 FRED 发出必然返回 HTTP 400 的请求。
- 如果显式参数全部属于排除列表，Spider 会以零请求正常结束。

示例：

```bash
# PAYEMS 会抓取，DGS10 会被清晰提示并跳过
scrapy crawl fred_economic_observation_vintage \
  -a mode=full \
  -a series_ids=PAYEMS,DGS10

# 全部不支持：零请求正常结束
scrapy crawl fred_economic_observation_vintage \
  -a mode=full \
  -a series_ids=DGS10,T10Y2Y
```
