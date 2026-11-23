# -*- coding: utf-8 -*-
import calendar
import re
from datetime import date

import scrapy

from maxcrawler.common.federal_reserve import (
    FED_BASE_URL, clean_text, content_hash, mysql_settings,
    normalize_crawl_mode, utcnow_text,
)


class FedFomcMeetingSpider(scrapy.Spider):
    """Synchronize the official FOMC meeting calendar into fed_fomc_meeting."""

    name = "fed_fomc_meeting"
    start_urls = [FED_BASE_URL + "/monetarypolicy/fomccalendars.htm"]
    custom_settings = {
        "RETRY_ENABLED": True, "RETRY_TIMES": 5, "DOWNLOAD_TIMEOUT": 30,
        "RANDOMIZE_DOWNLOAD_DELAY": "True", "DOWNLOAD_DELAY": 1,
        "CONCURRENT_REQUESTS": 1, "COOKIES_ENABLED": False,
        "ITEM_PIPELINES": {"maxcrawler.pipelines.MysqlTwistedPipline.MysqlTwistedPipline": 302},
        **mysql_settings()
    }

    def __init__(self, mode="full", years=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mode = normalize_crawl_mode(mode)
        self.explicit_years = set(int(x.strip()) for x in years.split(",") if x.strip()) if years else None

    def parse(self, response):
        current_year = date.today().year
        seen = 0
        for panel in response.css("div.panel.panel-default"):
            heading = clean_text(panel.css("div.panel-heading ::text").getall())
            match = re.search(r"(20\d{2})\s+FOMC Meetings", heading)
            if not match:
                continue
            year = int(match.group(1))
            if self.explicit_years and year not in self.explicit_years:
                continue
            if self.mode == "incremental" and not self.explicit_years and year < current_year - 1:
                continue
            for row in panel.css("div.fomc-meeting"):
                item = self.parse_meeting(response, row, year)
                if item:
                    seen += 1
                    yield item
        self.logger.info("Parsed FOMC meeting rows=%s mode=%s", seen, self.mode)

    def parse_meeting(self, response, row, year):
        month_label = clean_text(row.css(".fomc-meeting__month ::text").getall())
        date_label = clean_text(row.css(".fomc-meeting__date ::text").getall()).replace("*", "")
        if not month_label or not date_label:
            return None
        try:
            start_date, end_date = self.resolve_dates(year, month_label, date_label)
        except ValueError as exc:
            self.logger.warning("Skip unrecognized meeting date year=%s month=%s date=%s error=%s",
                                year, month_label, date_label, exc)
            return None
        links = [(clean_text(a.css("::text").getall()), response.urljoin(a.attrib.get("href")))
                 for a in row.css("a[href]")]
        statement_url = self.pick_url(links, "/pressreleases/monetary", "HTML")
        implementation_url = self.pick_url(links, "a1.htm", "Implementation Note")
        press_url = self.pick_href(links, "fomcpresconf")
        minutes_url = self.pick_href(links, "fomcminutes", prefer_html=True)
        sep_html = self.pick_href(links, "fomcprojtab", prefer_html=True)
        sep_pdf = self.pick_href(links, "fomcprojtab", prefer_pdf=True)
        meeting_id = end_date.strftime("%Y%m%d")
        raw_text = clean_text(row.css("::text").getall())
        return {
            "meeting_id": meeting_id,
            "_sql": {"sql": """
                INSERT INTO fed_fomc_meeting (
                    meeting_id, meeting_year, meeting_month_label, meeting_start_date,
                    meeting_end_date, has_sep, statement_url, implementation_note_url,
                    press_conference_url, minutes_url, sep_html_url, sep_pdf_url,
                    source_url, source_text, content_hash, crawled_at
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON DUPLICATE KEY UPDATE
                    meeting_month_label=VALUES(meeting_month_label),
                    meeting_start_date=VALUES(meeting_start_date), meeting_end_date=VALUES(meeting_end_date),
                    has_sep=VALUES(has_sep), statement_url=VALUES(statement_url),
                    implementation_note_url=VALUES(implementation_note_url),
                    press_conference_url=VALUES(press_conference_url), minutes_url=VALUES(minutes_url),
                    sep_html_url=VALUES(sep_html_url), sep_pdf_url=VALUES(sep_pdf_url),
                    source_url=VALUES(source_url), source_text=VALUES(source_text),
                    content_hash=VALUES(content_hash), crawled_at=VALUES(crawled_at)
            """, "params": (meeting_id, year, month_label, start_date.isoformat(), end_date.isoformat(),
                              1 if sep_html or sep_pdf else 0, statement_url, implementation_url,
                              press_url, minutes_url, sep_html, sep_pdf, response.url, raw_text,
                              content_hash(raw_text), utcnow_text())}
        }

    @staticmethod
    def resolve_dates(year, month_label, date_label):
        months = [part.strip() for part in month_label.split("/")]
        month_numbers = [list(calendar.month_abbr).index(m[:3]) for m in months]
        day_parts = [int(x) for x in re.findall(r"\d+", date_label)]
        if len(day_parts) == 1:
            day_parts.append(day_parts[0])
        start_month = month_numbers[0]
        end_month = month_numbers[-1]
        end_year = year + 1 if end_month < start_month else year
        return date(year, start_month, day_parts[0]), date(end_year, end_month, day_parts[-1])

    @staticmethod
    def pick_href(links, fragment, prefer_html=False, prefer_pdf=False):
        candidates = [url for _, url in links if fragment in url]
        if prefer_html:
            candidates = [url for url in candidates if url.endswith(".htm")] or candidates
        if prefer_pdf:
            candidates = [url for url in candidates if url.endswith(".pdf")] or candidates
        return candidates[0] if candidates else None

    @staticmethod
    def pick_url(links, fragment, label):
        for text, url in links:
            if fragment in url and (not label or label.lower() in text.lower()):
                return url
        return None
