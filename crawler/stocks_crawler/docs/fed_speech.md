# 美联储官员讲话抓取说明

- 爬虫名称：`fed_speech`
- 爬虫文件：`stocks_crawler/spiders/FedSpeech.py`
- 目标表：`fed_speech`、`fed_speech_stance`

从年度讲话目录发现详情页，保存日期、标题、官员、场合、地点、正文和附件，并直接更新讲话鹰鸽倾向。

## 运行模式

```bash
scrapy crawl fed_speech -a mode=incremental
scrapy crawl fed_speech -a mode=incremental -a lookback_days=45
scrapy crawl fed_speech -a mode=full -a start_year=2006
```

日常增量默认只处理最近30天。Spider先解析年度目录中的发布日期，超过日期窗口的详情页不会发起请求，避免每天重复下载当前年和上一年的全部讲话。

全量模式默认从2006年开始；也可用`-a years=2025,2026`指定年份。一条记录对应一篇讲话，详情页文件名作为`speech_id`，重复运行幂等更新。
