# 美联储经济预测与点阵图抓取说明

- 爬虫名称：`fed_economic_projection`
- 爬虫文件：`stocks_crawler/spiders/FedEconomicProjection.py`
- 目标表：`fed_economic_projection`

先从FOMC会议日历发现SEP HTML页面，再将每期全部表格结构化保存到`tables_json`。摘要表保存到`summary_table_json`，联邦基金利率分布表保存到`dot_plot_json`。一条记录对应一期SEP。

默认全量；增量模式抓当前年和上一年。可用`-a projection_dates=2026-03-18,2026-06-17`指定发布日期。
