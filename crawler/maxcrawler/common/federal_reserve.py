# -*- coding: utf-8 -*-
"""Shared helpers for Federal Reserve Board official-site spiders."""

import hashlib
import json
import os
import re
from datetime import date, datetime


FED_BASE_URL = "https://www.federalreserve.gov"
VALID_CRAWL_MODES = ("full", "incremental")


def mysql_settings():
    return {
        "MYSQL_HOST": os.getenv("FRED_MYSQL_HOST", "127.0.0.1"),
        "MYSQL_DBNAME": os.getenv("FRED_MYSQL_DBNAME", "macro_data"),
        "MYSQL_PORT": int(os.getenv("FRED_MYSQL_PORT", "3306")),
        "MYSQL_USER": os.getenv("FRED_MYSQL_USER", "root"),
        "MYSQL_PASSWORD": os.getenv("FRED_MYSQL_PASSWORD", "123456"),
    }


def normalize_crawl_mode(mode):
    normalized = (mode or "full").strip().lower()
    if normalized not in VALID_CRAWL_MODES:
        raise ValueError("mode must be one of %s" % ", ".join(VALID_CRAWL_MODES))
    return normalized


def clean_text(values):
    if isinstance(values, str):
        values = [values]
    text = " ".join(part.strip() for part in values if part and part.strip())
    return re.sub(r"\s+", " ", text).strip()


def content_hash(value):
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def utcnow_text():
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S.%f")


def parse_date(value, formats):
    value = clean_text(value)
    for pattern in formats:
        try:
            return datetime.strptime(value, pattern).date()
        except ValueError:
            continue
    raise ValueError("Unsupported date: %s" % value)


def parse_years(value, default_start, incremental_lookback=1):
    current_year = date.today().year
    if value:
        years = []
        for part in value.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                start, end = part.split("-", 1)
                years.extend(range(int(start), int(end) + 1))
            else:
                years.append(int(part))
        return sorted(set(years), reverse=True)
    return list(range(default_start, current_year + 1))


def absolute_url(response, href):
    return response.urljoin(href) if href else None
