# FRED当前观察值抓取说明

## 基本信息

- 爬虫名称：`fred_economic_observation_current`
- 爬虫文件：`maxcrawler/spiders/FredEconomicObservationCurrent.py`
- 目标表：`economic_observation_current`
- 核心接口：FRED API `https://api.stlouisfed.org/fred/`

## 抓取流程

1. 从内置的核心宏观指标列表读取 FRED Series ID，也可通过 `-a series_ids=...` 覆盖。
2. 使用 `FRED_API_KEY` 请求 FRED/ALFRED JSON API。
3. 校验响应并转换缺失值、日期和数值字段。
4. 通过 `MysqlTwistedPipline` 执行幂等写入，仅写入 `economic_observation_current`。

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

- 默认全量：从 `1900-01-01` 开始抓取。
- 指定增量：`-a mode=incremental`，默认滚动回看90天。
- 可用 `-a lookback_days=180` 调整回看窗口。
- 显式传入 `observation_start` 或 `observation_end` 时优先使用指定日期。

```bash
scrapy crawl fred_economic_observation_current -a mode=incremental
scrapy crawl fred_economic_observation_current -a mode=incremental -a lookback_days=180
```
