# -*- coding: utf-8 -*-
"""Shared helpers for CFTC Public Reporting Environment COT spiders."""
from __future__ import unicode_literals

import hashlib
import csv
import io
import os
import re
import zipfile
from datetime import date, datetime, timedelta
try:
    from urllib.parse import urlencode
except ImportError:
    from urllib import urlencode

API_BASE = "https://publicreporting.cftc.gov/resource"
BULK_BASE = "https://www.cftc.gov/files/dea/history"
VALID_MODES = ("full", "incremental")



from .macro_mysql import mysql_settings

def normalize_mode(mode):
    value = (mode or "full").strip().lower()
    if value not in VALID_MODES:
        raise ValueError("mode must be full or incremental")
    return value


def validate_date(value, name):
    if not value:
        return None
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        raise ValueError("%s must use YYYY-MM-DD" % name)
    return value


def resolve_date_window(mode, start_date=None, end_date=None, lookback_days=28):
    mode = normalize_mode(mode)
    start_date = validate_date(start_date, "start_date")
    end_date = validate_date(end_date, "end_date")
    if mode == "incremental" and not start_date:
        start_date = (date.today() - timedelta(days=int(lookback_days))).isoformat()
    if mode == "full" and not start_date:
        start_date = "1900-01-01"
    if not end_date:
        end_date = date.today().isoformat()
    if start_date and end_date and start_date > end_date:
        raise ValueError("start_date must not be after end_date")
    return mode, start_date, end_date


def api_url(dataset_id, limit=5000, offset=0, start_date=None, end_date=None):
    clauses = []
    if start_date:
        clauses.append("report_date_as_yyyy_mm_dd >= '%sT00:00:00.000'" % start_date)
    if end_date:
        clauses.append("report_date_as_yyyy_mm_dd <= '%sT23:59:59.999'" % end_date)
    params = {
        "$limit": int(limit),
        "$offset": int(offset),
        "$order": "report_date_as_yyyy_mm_dd ASC,cftc_contract_market_code ASC",
    }
    if clauses:
        params["$where"] = " AND ".join(clauses)
    return "%s/%s.json?%s" % (API_BASE, dataset_id, urlencode(params))


def bulk_url(report_name, year):
    """Official annual COT ZIP files; avoids Socrata/IP-specific 403s."""
    filename = "fut_fin_txt_%s.zip" if report_name == "tff" else "fut_disagg_txt_%s.zip"
    return "%s/%s" % (BULK_BASE, filename % int(year))


def bulk_years(start_date, end_date):
    return range(int(start_date[:4]), int(end_date[:4]) + 1)


def _normalized_header(value):
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")


def bulk_rows(body, start_date, end_date):
    """Read an official CFTC annual ZIP and yield Socrata-compatible dicts."""
    archive = zipfile.ZipFile(io.BytesIO(body))
    names = [name for name in archive.namelist() if not name.endswith("/")]
    if not names:
        raise ValueError("CFTC bulk archive is empty")
    stream = io.TextIOWrapper(archive.open(names[0]), encoding="utf-8-sig", errors="replace")
    reader = csv.DictReader(stream)
    for source in reader:
        row = {_normalized_header(key): value.strip() if isinstance(value, str) else value
               for key, value in source.items() if key}
        report_date = date_value(first(row, "report_date_as_yyyy_mm_dd", "report_date_as_yyyy_mm_dd"))
        if report_date and start_date <= report_date <= end_date:
            yield row


def first(row, *names):
    for name in names:
        value = row.get(name)
        if value not in (None, "", "."):
            return value
    return None


def integer_value(value):
    if value in (None, "", "."):
        return None
    return int(float(value))


def decimal_value(value):
    return None if value in (None, "", ".") else value


def date_value(value):
    if not value:
        return None
    return value[:10]


def datetime_value(value):
    if not value:
        return None
    value = value.replace("T", " ").replace("Z", "")
    return value[:26]


def row_hash(parts):
    text = "|".join("" if value is None else str(value) for value in parts)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def utcnow_text():
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S.%f")
