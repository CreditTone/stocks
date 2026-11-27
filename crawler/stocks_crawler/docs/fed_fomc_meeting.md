# 美联储FOMC会议日历抓取说明

- 爬虫名称：`fed_fomc_meeting`
- 爬虫文件：`stocks_crawler/spiders/FedFomcMeeting.py`
- 目标表：`fed_fomc_meeting`
- 核心页面：`https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm`

抓取每次FOMC会议的起止日期、声明、实施说明、新闻发布会、会议纪要和SEP链接。默认全量；`-a mode=incremental`仅处理当前年和上一年；可用`-a years=2025,2026`指定年份。

每条记录对应一次FOMC会议，按会议结束日生成`meeting_id`，使用`ON DUPLICATE KEY UPDATE`幂等更新。
