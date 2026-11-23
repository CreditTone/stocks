# -*- coding: utf-8 -*-
import calendar
import re
from datetime import date

import scrapy

from maxcrawler.common.federal_reserve import (
    FED_BASE_URL, clean_text, content_hash, mysql_settings,
    normalize_crawl_mode, utcnow_text,
)


class FedEventCalendarSpider(scrapy.Spider):
    """Synchronize official monthly event-calendar entries into fed_event_calendar."""

    name = "fed_event_calendar"
    custom_settings = {
        "RETRY_ENABLED": True, "RETRY_TIMES": 5, "DOWNLOAD_TIMEOUT": 30,
        "RANDOMIZE_DOWNLOAD_DELAY": "True", "DOWNLOAD_DELAY": 1,
        "CONCURRENT_REQUESTS": 1, "COOKIES_ENABLED": False,
        "ITEM_PIPELINES": {"maxcrawler.pipelines.MysqlTwistedPipline.MysqlTwistedPipline": 302},
        **mysql_settings()
    }

    def __init__(self, mode="full", start_year="2016", end_year=None,
                 months=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mode = normalize_crawl_mode(mode)
        self.start_year = int(start_year)
        self.end_year = int(end_year or date.today().year)
        self.explicit_months = [x.strip() for x in months.split(",") if x.strip()] if months else None

    def start_requests(self):
        for year, month in self.resolve_months():
            name = calendar.month_name[month].lower()
            url = FED_BASE_URL + "/newsevents/%s-%s.htm" % (year, name)
            yield scrapy.Request(url, callback=self.parse_month,
                                 cb_kwargs={"year": year, "month": month})

    def resolve_months(self):
        if self.explicit_months:
            return [(int(value[:4]), int(value[5:7])) for value in self.explicit_months]
        today = date.today()
        if self.mode == "incremental":
            values = []
            for offset in (-1, 0, 1, 2):
                raw = today.year * 12 + today.month - 1 + offset
                values.append((raw // 12, raw % 12 + 1))
            return values
        return [(year, month) for year in range(self.start_year, self.end_year + 1)
                for month in range(1, 13)]

    def parse_month(self, response, year, month):
        current_section = None
        count = 0
        article = response.css("#article")
        for node in article.xpath('.//div[contains(@class,"cal-nojs__rowTitle")] | .//div[contains(@class,"panel-unstyled")]'):
            classes = node.attrib.get("class", "")
            if "cal-nojs__rowTitle" in classes:
                current_section = clean_text(node.css("::text").getall())
                continue
            row = node.css(".panel-body > .row")
            cols = row.xpath("./div")
            if len(cols) < 3:
                continue
            time_text = clean_text(cols[0].css("::text").getall())
            middle = cols[1]
            day_text = clean_text(cols[2].css("::text").getall())
            days = [int(value) for value in re.findall(r"\b(\d{1,2})\b", day_text)
                    if 1 <= int(value) <= calendar.monthrange(year, month)[1]]
            if not days:
                continue
            title = clean_text(middle.css(".calendar__title ::text").getall())
            paragraphs = [clean_text(p.css("::text").getall()) for p in middle.css("p")]
            paragraphs = [p for p in paragraphs if p and p != title and p != "Watch Live"]
            lead = paragraphs[0] if paragraphs else ""
            description = paragraphs[-1] if len(paragraphs) > 1 else None
            event_type, speaker = self.parse_lead(lead, current_section)
            event_url = middle.css('a:not(.watchLive)::attr(href)').get()
            live_url = middle.css("a.watchLive::attr(href)").get()
            source_text = clean_text(node.css("::text").getall())
            for day in sorted(set(days)):
                event_date = date(year, month, day).isoformat()
                event_id = content_hash({"date": event_date, "time": time_text,
                                         "section": current_section, "title": title or lead,
                                         "speaker": speaker})
                count += 1
                yield {
                    "event_id": event_id,
                    "_sql": {"sql": """
                        INSERT INTO fed_event_calendar (
                            event_id, event_date, event_time_text, event_type, title,
                            speaker_name, location, description, event_url, live_url,
                            source_url, source_text, content_hash, crawled_at
                        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE
                            event_time_text=VALUES(event_time_text), event_type=VALUES(event_type),
                            title=VALUES(title), speaker_name=VALUES(speaker_name),
                            location=VALUES(location), description=VALUES(description),
                            event_url=VALUES(event_url), live_url=VALUES(live_url),
                            source_url=VALUES(source_url), source_text=VALUES(source_text),
                            content_hash=VALUES(content_hash), crawled_at=VALUES(crawled_at)
                    """, "params": (event_id, event_date, time_text, event_type,
                                      title or lead or current_section or "Federal Reserve event",
                                      speaker, description, description,
                                      response.urljoin(event_url) if event_url else None,
                                      response.urljoin(live_url) if live_url else None,
                                      response.url, source_text, content_hash(source_text), utcnow_text())}
                }
        self.logger.info("Calendar month=%s-%02d rows=%s", year, month, count)

    @staticmethod
    def parse_lead(lead, section):
        if " - " in lead:
            event_type, speaker = lead.split(" - ", 1)
            return event_type.strip(), speaker.strip()
        return (section or "event").strip(), None
