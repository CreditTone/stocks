# -*- coding: utf-8 -*-
import json
import re
from datetime import date

import scrapy

from maxcrawler.common.federal_reserve import (
    FED_BASE_URL, clean_text, content_hash, mysql_settings,
    normalize_crawl_mode, utcnow_text,
)


class FedEconomicProjectionSpider(scrapy.Spider):
    """Store each official SEP HTML release and its tables as structured JSON."""

    name = "fed_economic_projection"
    custom_settings = {
        "RETRY_ENABLED": True, "RETRY_TIMES": 5, "DOWNLOAD_TIMEOUT": 60,
        "RANDOMIZE_DOWNLOAD_DELAY": "True", "DOWNLOAD_DELAY": 1,
        "CONCURRENT_REQUESTS": 1, "COOKIES_ENABLED": False,
        "ITEM_PIPELINES": {"maxcrawler.pipelines.MysqlTwistedPipline.MysqlTwistedPipline": 302},
        **mysql_settings()
    }

    def __init__(self, mode="full", projection_dates=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mode = normalize_crawl_mode(mode)
        self.projection_dates = set(x.strip() for x in projection_dates.split(",") if x.strip()) if projection_dates else None

    def start_requests(self):
        yield scrapy.Request(FED_BASE_URL + "/monetarypolicy/fomccalendars.htm", callback=self.parse_calendar)

    def parse_calendar(self, response):
        current_year = date.today().year
        links = []
        for href in response.css('a[href*="fomcprojtab"]::attr(href)').getall():
            if not href.endswith(".htm"):
                continue
            match = re.search(r"(20\d{6})", href)
            if not match:
                continue
            raw_date = match.group(1)
            iso_date = "%s-%s-%s" % (raw_date[:4], raw_date[4:6], raw_date[6:])
            if self.projection_dates and iso_date not in self.projection_dates:
                continue
            if self.mode == "incremental" and not self.projection_dates and int(raw_date[:4]) < current_year - 1:
                continue
            links.append((iso_date, response.urljoin(href)))
        for projection_date, url in sorted(set(links)):
            yield scrapy.Request(url, callback=self.parse_projection,
                                 cb_kwargs={"projection_date": projection_date})
        self.logger.info("Scheduled SEP pages=%s mode=%s", len(set(links)), self.mode)

    def parse_projection(self, response, projection_date):
        tables = []
        summary = None
        dot_plot = None
        for index, table in enumerate(response.css("table")):
            heading = clean_text(table.xpath("preceding::*[self::h3 or self::h4 or self::h5][1]//text()").getall())
            rows = []
            for tr in table.css("tr"):
                cells = [clean_text(cell.css("::text").getall()) for cell in tr.css("th, td")]
                if any(cells):
                    rows.append(cells)
            record = {"index": index, "heading": heading, "rows": rows}
            tables.append(record)
            heading_lower = heading.lower()
            if summary is None and ("summary of economic projections" in heading_lower or
                                    "economic projections" in heading_lower or index == 0):
                summary = record
            if "appropriate target range" in heading_lower and "federal funds rate" in heading_lower:
                dot_plot = record
        title = clean_text(response.css("#article h2::text, #article h3::text, title::text").getall())
        year_source = json.dumps([summary, dot_plot], ensure_ascii=False)
        projection_years = sorted(set(re.findall(r"\b20\d{2}\b", year_source)))
        meeting_id = projection_date.replace("-", "")
        pdf_href = response.css('a[href$=".pdf"][href*="fomcprojtab"]::attr(href)').get()
        if not pdf_href:
            pdf_href = "/monetarypolicy/files/fomcprojtabl%s.pdf" % meeting_id
        payload_hash = content_hash(tables)
        yield {
            "projection_date": projection_date,
            "_sql": {"sql": """
                INSERT INTO fed_economic_projection (
                    projection_date, meeting_id, title, projection_years_json,
                    summary_table_json, dot_plot_json, tables_json, source_url,
                    pdf_url, content_hash, crawled_at
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON DUPLICATE KEY UPDATE
                    meeting_id=VALUES(meeting_id), title=VALUES(title),
                    projection_years_json=VALUES(projection_years_json),
                    summary_table_json=VALUES(summary_table_json), dot_plot_json=VALUES(dot_plot_json),
                    tables_json=VALUES(tables_json), source_url=VALUES(source_url),
                    pdf_url=VALUES(pdf_url), content_hash=VALUES(content_hash), crawled_at=VALUES(crawled_at)
            """, "params": (projection_date, meeting_id, title,
                              json.dumps(projection_years),
                              json.dumps(summary, ensure_ascii=False) if summary else None,
                              json.dumps(dot_plot, ensure_ascii=False) if dot_plot else None,
                              json.dumps(tables, ensure_ascii=False), response.url,
                              response.urljoin(pdf_href) if pdf_href else None,
                              payload_hash, utcnow_text())}
        }
