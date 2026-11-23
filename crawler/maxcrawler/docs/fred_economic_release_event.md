# FRED发布日历抓取说明

## 基本信息

- 爬虫名称：`fred_economic_release_event`
- 爬虫文件：`maxcrawler/spiders/FredEconomicReleaseEvent.py`
- 目标表：`economic_release_event`
- 核心接口：FRED API `https://api.stlouisfed.org/fred/`

## 抓取流程

1. 从内置的核心宏观指标列表读取 FRED Series ID，也可通过 `-a series_ids=...` 覆盖。
2. 使用 `FRED_API_KEY` 请求 FRED/ALFRED JSON API。
3. 校验响应并转换缺失值、日期和数值字段。
4. 通过 `MysqlTwistedPipline` 执行幂等写入，仅写入 `economic_release_event`。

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

- 默认全量：抓取完整FRED实时版本区间。
- 指定增量：`-a mode=incremental`，默认回看最近30天的实时版本。
- 可用 `lookback_days`、`realtime_start`、`realtime_end` 覆盖窗口。

```bash
scrapy crawl fred_economic_release_event -a mode=incremental
scrapy crawl fred_economic_release_event -a mode=incremental -a lookback_days=60
```
