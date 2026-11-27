# 美联储事件日历抓取说明

- 爬虫名称：`fed_event_calendar`
- 爬虫文件：`stocks_crawler/spiders/FedEventCalendar.py`
- 目标表：`fed_event_calendar`、`fed_policy_risk_window`

抓取美联储官网月度日历中的讲话、证词、会议和统计发布安排，并直接生成未来政策风险窗口。

## 运行模式

```bash
scrapy crawl fed_event_calendar -a mode=incremental
scrapy crawl fed_event_calendar -a months=2026-11,2026-12
```

增量模式覆盖上月、当月和下月。它不会提前请求下下月尚未发布的页面，因此在2026年11月不会访问尚不存在的`2027-january.htm`并产生404。需要更远月份时，应在官网页面发布后显式传入`months`。

默认全量从2016年开始。事件ID由日期、时间、栏目、标题和讲话人生成，支持幂等刷新。
