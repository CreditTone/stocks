# 美联储事件日历抓取说明

- 爬虫名称：`fed_event_calendar`
- 爬虫文件：`maxcrawler/spiders/FedEventCalendar.py`
- 目标表：`fed_event_calendar`

抓取美联储官网月度日历中的讲话、证词、会议和统计发布安排。默认全量从2016年开始；增量模式覆盖上月、当月及未来两个月。可用`-a months=2026-11,2026-12`指定月份。

事件ID由日期、时间、栏目、标题和讲话人生成，支持幂等刷新。
