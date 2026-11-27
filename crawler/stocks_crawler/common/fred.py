# -*- coding: utf-8 -*-
"""Shared helpers for FRED/ALFRED spiders."""

import hashlib
import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, Optional
from urllib.parse import urlencode


FRED_API_BASE = "https://api.stlouisfed.org/fred"

# High-frequency series are current-state inputs rather than useful ALFRED
# revision histories; excluding them also avoids FRED's vintage-date limit.
NON_VINTAGE_DAILY_SERIES_IDS = frozenset((
    "DFF", "DGS2", "DGS5", "DGS10", "DGS30",
    "DFII5", "DFII10", "DFII30", "T10Y2Y", "T10Y3M",
    "T5YIE", "T10YIE", "T5YIFR", "BAMLH0A0HYM2", "BAMLC0A0CM",
    "BAMLH0A3HYC", "DTWEXBGS",
))
DEFAULT_SERIES_IDS = (
    "DFF", "FEDFUNDS",
    "DGS2", "DGS5", "DGS10", "DGS30",
    "T10Y2Y", "T10Y3M",
    "DFII5", "DFII10", "DFII30",
    "T5YIE", "T10YIE", "T5YIFR",
    "CPIAUCSL", "CPILFESL", "PCEPI", "PCEPILFE", "PPIFIS",
    "PAYEMS", "UNRATE", "JTSJOL",
    "INDPRO", "TCU",
    "NFCI", "ANFCI", "STLFSI4",
    "BAMLH0A0HYM2", "BAMLC0A0CM",
    "DTWEXBGS", "M2SL", "TOTBKCR", "UMCSENT",
    # Recession/systemic-risk monitoring additions.
    "DFEDTARU", "WALCL",
    "BAMLH0A3HYC", "BUSLOANS", "DRTSCILM", "DRTSCIS",
    "ICSA", "IC4WSA", "CCSA", "SAHMREALTIME", "TEMPHELPS",
    "RRSFS", "PCEC96", "HOUST", "PERMIT", "GDPC1", "CFNAI",
)

CATEGORY_BY_SERIES = {
    "DFF": "policy_rate", "FEDFUNDS": "policy_rate",
    "DGS2": "treasury_yield", "DGS5": "treasury_yield",
    "DGS10": "treasury_yield", "DGS30": "treasury_yield",
    "T10Y2Y": "yield_curve", "T10Y3M": "yield_curve",
    "DFII5": "real_rate", "DFII10": "real_rate", "DFII30": "real_rate",
    "T5YIE": "inflation_expect", "T10YIE": "inflation_expect",
    "T5YIFR": "inflation_expect",
    "CPIAUCSL": "inflation", "CPILFESL": "inflation",
    "PCEPI": "inflation", "PCEPILFE": "inflation", "PPIFIS": "inflation",
    "PAYEMS": "labor", "UNRATE": "labor", "JTSJOL": "labor",
    "INDPRO": "production", "TCU": "production",
    "NFCI": "financial_condition", "ANFCI": "financial_condition",
    "STLFSI4": "financial_condition",
    "BAMLH0A0HYM2": "credit_spread", "BAMLC0A0CM": "credit_spread",
    "DTWEXBGS": "usd",
    "M2SL": "money_credit", "TOTBKCR": "money_credit",
    "UMCSENT": "confidence",
    "DFEDTARU": "policy_rate", "WALCL": "liquidity",
    "BAMLH0A3HYC": "credit_spread", "BUSLOANS": "money_credit",
    "DRTSCILM": "credit_conditions", "DRTSCIS": "credit_conditions",
    "ICSA": "labor", "IC4WSA": "labor", "CCSA": "labor",
    "SAHMREALTIME": "labor", "TEMPHELPS": "labor",
    "RRSFS": "consumption", "PCEC96": "consumption",
    "HOUST": "housing", "PERMIT": "housing",
    "GDPC1": "production", "CFNAI": "production",
}

TITLE_ZH_BY_SERIES = {
    "DFF": "有效联邦基金利率（日）", "FEDFUNDS": "有效联邦基金利率（月）",
    "DGS2": "美国2年期国债收益率", "DGS5": "美国5年期国债收益率",
    "DGS10": "美国10年期国债收益率", "DGS30": "美国30年期国债收益率",
    "T10Y2Y": "10年-2年期限利差", "T10Y3M": "10年-3个月期限利差",
    "DFII5": "5年期TIPS实际利率", "DFII10": "10年期TIPS实际利率",
    "DFII30": "30年期TIPS实际利率",
    "T5YIE": "5年盈亏平衡通胀率", "T10YIE": "10年盈亏平衡通胀率",
    "T5YIFR": "5年后5年远期通胀预期",
    "CPIAUCSL": "CPI", "CPILFESL": "核心CPI", "PCEPI": "PCE价格指数",
    "PCEPILFE": "核心PCE价格指数", "PPIFIS": "最终需求PPI",
    "PAYEMS": "非农就业人数", "UNRATE": "失业率", "JTSJOL": "JOLTS职位空缺",
    "INDPRO": "工业生产指数", "TCU": "产能利用率",
    "NFCI": "芝加哥联储全国金融条件指数",
    "ANFCI": "芝加哥联储调整后金融条件指数",
    "STLFSI4": "圣路易斯联储金融压力指数",
    "BAMLH0A0HYM2": "美国高收益债OAS",
    "BAMLC0A0CM": "美国投资级公司债OAS",
    "DTWEXBGS": "名义广义美元指数", "M2SL": "M2货币供应量",
    "TOTBKCR": "商业银行信贷总额", "UMCSENT": "密歇根大学消费者信心指数",
    "DFEDTARU": "联邦基金目标利率上限", "WALCL": "美联储总资产",
    "BAMLH0A3HYC": "CCC级及以下高收益债OAS", "BUSLOANS": "工商企业贷款",
    "DRTSCILM": "SLOOS大中型企业贷款标准收紧比例",
    "DRTSCIS": "SLOOS小型企业贷款标准收紧比例",
    "ICSA": "首次申请失业金人数", "IC4WSA": "初请失业金四周均值",
    "CCSA": "持续申请失业金人数", "SAHMREALTIME": "萨姆规则实时指标",
    "TEMPHELPS": "临时帮助服务就业人数", "RRSFS": "实际零售销售",
    "PCEC96": "实际个人消费支出", "HOUST": "新屋开工",
    "PERMIT": "建筑许可", "GDPC1": "实际GDP",
    "CFNAI": "芝加哥联储全国活动指数",
}

UPDATE_FREQUENCY = {
    "D": "daily", "W": "weekly", "BW": "weekly", "M": "monthly",
    "Q": "quarterly", "SA": "quarterly", "A": "annual",
}


from .macro_mysql import mysql_settings

def parse_series_ids(value: Optional[str]) -> Iterable[str]:
    if not value:
        return DEFAULT_SERIES_IDS
    return tuple(part.strip() for part in value.split(",") if part.strip())


def require_api_key(value: Optional[str] = None) -> str:
    api_key = value or os.getenv("FRED_API_KEY")
    if not api_key:
        raise ValueError("FRED_API_KEY is required; export it or pass -a api_key=<key>")
    return api_key


def api_url(path: str, api_key: str, **params: Any) -> str:
    query = {"api_key": api_key, "file_type": "json"}
    query.update({key: value for key, value in params.items() if value is not None})
    return "%s/%s?%s" % (FRED_API_BASE, path.lstrip("/"), urlencode(query))


def parse_fred_datetime(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    parsed = None
    for candidate, pattern in (
        (value, "%Y-%m-%d %H:%M:%S%z"),
        (value, "%Y-%m-%d %H:%M:%S.%f%z"),
        (value[:19], "%Y-%m-%d %H:%M:%S"),
    ):
        try:
            parsed = datetime.strptime(candidate, pattern)
            break
        except ValueError:
            continue
    if parsed is None:
        raise ValueError("Unsupported FRED datetime: %s" % value)
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed.strftime("%Y-%m-%d %H:%M:%S.%f")


def decimal_value(value: Any):
    if value in (None, "", "."):
        return None
    return value


def request_fingerprint(endpoint: str, params: Dict[str, Any]) -> str:
    payload = json.dumps({"endpoint": endpoint, "params": params}, sort_keys=True,
                         ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()

VALID_CRAWL_MODES = ("full", "incremental")


def normalize_crawl_mode(mode: Optional[str]) -> str:
    normalized = (mode or "full").strip().lower()
    if normalized not in VALID_CRAWL_MODES:
        raise ValueError(
            "mode must be one of %s, got %r" % (", ".join(VALID_CRAWL_MODES), mode)
        )
    return normalized


def resolve_date_window(mode: str, explicit_start: Optional[str],
                        explicit_end: Optional[str], full_start: str,
                        full_end: Optional[str], lookback_days: int):
    """Resolve full/incremental request dates while allowing explicit overrides."""
    from datetime import date, timedelta

    normalized_mode = normalize_crawl_mode(mode)
    if normalized_mode == "full":
        start = explicit_start or full_start
        end = explicit_end or full_end
    else:
        today = date.today()
        start = explicit_start or (today - timedelta(days=int(lookback_days))).isoformat()
        end = explicit_end or today.isoformat()
    return start, end
