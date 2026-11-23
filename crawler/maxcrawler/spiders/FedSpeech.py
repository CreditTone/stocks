# -*- coding: utf-8 -*-
import json
import re
from datetime import date
from urllib.parse import urlparse

import scrapy

from maxcrawler.common.federal_reserve import (
    FED_BASE_URL, clean_text, content_hash, mysql_settings,
    normalize_crawl_mode, parse_date, parse_years, utcnow_text,
)


class FedSpeechSpider(scrapy.Spider):
    """Synchronize Federal Reserve Board speeches and testimony into fed_speech."""

    name = "fed_speech"
    custom_settings = {
        "RETRY_ENABLED": True, "RETRY_TIMES": 5, "DOWNLOAD_TIMEOUT": 60,
        "RANDOMIZE_DOWNLOAD_DELAY": "True", "DOWNLOAD_DELAY": 1,
        "CONCURRENT_REQUESTS": 1, "COOKIES_ENABLED": False,
        "ITEM_PIPELINES": {"maxcrawler.pipelines.MysqlTwistedPipline.MysqlTwistedPipline": 302},
        **mysql_settings()
    }

    def __init__(self, mode="full", years=None, start_year="2006", *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mode = normalize_crawl_mode(mode)
        all_years = parse_years(years, int(start_year))
        current_year = date.today().year
        self.years = all_years if self.mode == "full" or years else [current_year, current_year - 1]

    def start_requests(self):
        for year in self.years:
            url = FED_BASE_URL + "/newsevents/speech/%s-speeches.htm" % year
            yield scrapy.Request(url, callback=self.parse_listing, cb_kwargs={"year": year})

    def parse_listing(self, response, year):
        count = 0
        for row in response.css("div.eventlist > div > div.row"):
            href = row.css('.eventlist__event a[href*="/newsevents/speech/"]::attr(href)').get()
            date_text = clean_text(row.css(".eventlist__time time::text").getall())
            if not href or not date_text:
                continue
            count += 1
            listing = {
                "speech_date": parse_date(date_text, ("%m/%d/%Y",)).isoformat(),
                "speaker": clean_text(row.css(".news__speaker::text").getall()),
                "title": clean_text(row.css(".eventlist__event em::text").getall()),
                "location": clean_text(row.xpath('.//*[contains(concat(" ", normalize-space(@class), " "), " eventlist__event ")]/p[not(@class="news__speaker") and not(a)]//text()').getall()),
            }
            yield scrapy.Request(response.urljoin(href), callback=self.parse_detail,
                                 cb_kwargs={"listing": listing})
        self.logger.info("Speech listing year=%s rows=%s", year, count)

    def parse_detail(self, response, listing):
        article = response.css("#article")
        date_text = clean_text(article.css(".article__time::text").getall())
        speech_date = parse_date(date_text, ("%B %d, %Y",)).isoformat() if date_text else listing["speech_date"]
        title = clean_text(article.css(".heading .title ::text").getall()) or listing["title"]
        speaker = clean_text(article.css(".heading .speaker ::text").getall()) or listing["speaker"]
        location = clean_text(article.css(".heading .location ::text").getall()) or listing["location"]
        body = article.xpath('./div[contains(concat(" ", normalize-space(@class), " "), " col-sm-8 ") and not(contains(concat(" ", normalize-space(@class), " "), " heading "))]')
        body_text = clean_text(body.xpath("./p//text() | ./h2//text() | ./h3//text() | ./ul//text() | ./ol//text()").getall())
        if not body_text:
            body_text = clean_text(article.css("div.col-xs-12.col-sm-8.col-md-8 ::text").getall())
        attachments = [response.urljoin(href) for href in article.css('a[href$=".pdf"]::attr(href)').getall()]
        speech_id = urlparse(response.url).path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        role = speaker.split(" ", 1)[0] if speaker else None
        combined_hash = content_hash({"title": title, "speaker": speaker, "location": location, "content": body_text})
        yield {
            "speech_id": speech_id,
            "_sql": {"sql": """
                INSERT INTO fed_speech (
                    speech_id, speech_date, title, speaker_name, speaker_role,
                    event_name, location, speech_type, content, source_url,
                    attachment_urls_json, content_hash, crawled_at
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON DUPLICATE KEY UPDATE
                    speech_date=VALUES(speech_date), title=VALUES(title),
                    speaker_name=VALUES(speaker_name), speaker_role=VALUES(speaker_role),
                    event_name=VALUES(event_name), location=VALUES(location),
                    speech_type=VALUES(speech_type), content=VALUES(content),
                    attachment_urls_json=VALUES(attachment_urls_json),
                    content_hash=VALUES(content_hash), crawled_at=VALUES(crawled_at)
            """, "params": (speech_id, speech_date, title, speaker, role,
                              location, location, "speech", body_text, response.url,
                              json.dumps(attachments), combined_hash, utcnow_text())}
        }
