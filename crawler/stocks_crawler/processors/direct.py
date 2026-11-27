# -*- coding: utf-8 -*-
"""Python business processors invoked inside the pipeline transaction."""
from __future__ import unicode_literals

from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP


FRED_SERIES = {
    "DFF": ("macro_interest_rate", "fed_funds_effective_rate", None),
    "FEDFUNDS": ("macro_interest_rate", "fed_funds_monthly_rate", None),
    "DGS2": ("macro_interest_rate", "treasury_2y", None),
    "DGS5": ("macro_interest_rate", "treasury_5y", None),
    "DGS10": ("macro_interest_rate", "treasury_10y", None),
    "DGS30": ("macro_interest_rate", "treasury_30y", None),
    "T10Y2Y": ("macro_interest_rate", "spread_2s10s", "is_2s10s_inverted"),
    "T10Y3M": ("macro_interest_rate", "spread_3m10y", "is_3m10y_inverted"),
    "DFII5": ("macro_interest_rate", "real_rate_5y", None),
    "DFII10": ("macro_interest_rate", "real_rate_10y", None),
    "DFII30": ("macro_interest_rate", "real_rate_30y", None),
    "T5YIE": ("macro_interest_rate", "breakeven_inflation_5y", None),
    "T10YIE": ("macro_interest_rate", "breakeven_inflation_10y", None),
    "T5YIFR": ("macro_interest_rate", "forward_inflation_5y5y", None),
    "CPIAUCSL": ("macro_inflation", "cpi_index", ("cpi_mom_pct", "cpi_yoy_pct", "month")),
    "CPILFESL": ("macro_inflation", "core_cpi_index", ("core_cpi_mom_pct", "core_cpi_yoy_pct", "month")),
    "PCEPI": ("macro_inflation", "pce_index", ("pce_mom_pct", "pce_yoy_pct", "month")),
    "PCEPILFE": ("macro_inflation", "core_pce_index", ("core_pce_mom_pct", "core_pce_yoy_pct", "month")),
    "PPIFIS": ("macro_inflation", "ppi_final_demand_index", ("ppi_mom_pct", "ppi_yoy_pct", "month")),
    "PAYEMS": ("macro_labor_market", "nonfarm_payrolls", ("nonfarm_payrolls_change", "nonfarm_payrolls_yoy_change", "delta")),
    "UNRATE": ("macro_labor_market", "unemployment_rate", None),
    "JTSJOL": ("macro_labor_market", "job_openings", ("job_openings_mom_change", "job_openings_yoy_change", "delta")),
    "INDPRO": ("macro_economic_activity", "industrial_production_index", ("industrial_production_mom_pct", "industrial_production_yoy_pct", "month")),
    "TCU": ("macro_economic_activity", "capacity_utilization", ("capacity_utilization_mom_change", "capacity_utilization_yoy_change", "delta")),
    "NFCI": ("macro_financial_condition", "nfci", None),
    "ANFCI": ("macro_financial_condition", "adjusted_nfci", None),
    "STLFSI4": ("macro_financial_condition", "stlouis_financial_stress", None),
    "BAMLC0A0CM": ("macro_financial_condition", "investment_grade_oas", "credit_spread"),
    "BAMLH0A0HYM2": ("macro_financial_condition", "high_yield_oas", "credit_spread"),
    "M2SL": ("macro_money_credit", "m2", ("m2_mom_pct", "m2_yoy_pct", "month")),
    "TOTBKCR": ("macro_money_credit", "bank_credit", ("bank_credit_wow_pct", "bank_credit_yoy_pct", "week")),
}


def _upsert(cursor, table, date_value, fields, retrieved_at):
    values = {"observation_date": date_value}
    values.update(fields)
    values["source_max_retrieved_at"] = retrieved_at
    columns = list(values)
    updates = [x for x in columns if x != "observation_date"]
    sql = "INSERT INTO `%s` (%s) VALUES (%s) AS new ON DUPLICATE KEY UPDATE %s" % (
        table, ",".join("`%s`" % x for x in columns),
        ",".join(["%s"] * len(columns)),
        ",".join("`%s`=new.`%s`" % (x, x) for x in updates),
    )
    cursor.execute(sql, tuple(values[x] for x in columns))


def _date_shift(date_text, months=0, days=0):
    # MySQL performs exact calendar shifts so month-end behavior is consistent.
    if months:
        return "DATE_SUB(%s, INTERVAL %s MONTH)", (date_text, months)
    return "DATE_SUB(%s, INTERVAL %s DAY)", (date_text, days)


def _prior(cursor, table, column, date_text, months=0, days=0):
    expr, params = _date_shift(date_text, months, days)
    cursor.execute(
        "SELECT `%s` AS value FROM `%s` WHERE observation_date=%s" % (column, table, expr),
        params,
    )
    row = cursor.fetchone()
    return row.get("value") if row else None


def _pct(value, prior):
    if value is None or prior in (None, 0, Decimal("0")):
        return None
    return (Decimal(str(value)) / Decimal(str(prior)) - Decimal("1")) * Decimal("100")


def _safe_div(numerator, denominator):
    if numerator is None or denominator in (None, 0, Decimal("0")):
        return None
    return Decimal(str(numerator)) / Decimal(str(denominator))


def process_fred_observation(cursor, payload):
    series_id = payload["series_id"]
    if payload.get("value") is None:
        return
    # Keep every configured FRED series in a narrow, analysis-ready table. This
    # lets the risk engine consume new indicators without widening legacy macro
    # tables, while existing mapped series continue to update those tables.
    cursor.execute(
        "INSERT INTO risk_indicator_observation_current "
        "(series_id,observation_date,value,source_name,retrieved_at) "
        "VALUES (%s,%s,%s,'FRED',%s) AS new "
        "ON DUPLICATE KEY UPDATE value=new.value,retrieved_at=new.retrieved_at",
        (series_id, payload["observation_date"], Decimal(str(payload["value"])),
         payload["retrieved_at"]),
    )
    mapping = FRED_SERIES.get(series_id)
    if not mapping:
        return
    table, column, derived = mapping
    date_text, value = payload["observation_date"], Decimal(str(payload["value"]))
    fields = {column: value}
    if isinstance(derived, tuple):
        short_col, year_col, mode = derived
        short_prior = _prior(cursor, table, column, date_text, months=1 if mode != "week" else 0,
                             days=7 if mode == "week" else 0)
        year_prior = _prior(cursor, table, column, date_text, months=12 if mode != "week" else 0,
                            days=364 if mode == "week" else 0)
        if mode in ("month", "week"):
            fields[short_col], fields[year_col] = _pct(value, short_prior), _pct(value, year_prior)
        else:
            fields[short_col] = value - short_prior if short_prior is not None else None
            fields[year_col] = value - year_prior if year_prior is not None else None
    elif derived and derived.startswith("is_"):
        fields[derived] = value < 0
    _upsert(cursor, table, date_text, fields, payload.get("retrieved_at") or datetime.utcnow())

    if derived == "credit_spread":
        cursor.execute(
            "SELECT investment_grade_oas,high_yield_oas FROM macro_financial_condition WHERE observation_date=%s",
            (date_text,),
        )
        row = cursor.fetchone() or {}
        ig, hy = row.get("investment_grade_oas"), row.get("high_yield_oas")
        if ig is not None and hy is not None:
            _upsert(cursor, table, date_text, {"high_yield_ig_spread": hy - ig}, payload.get("retrieved_at"))


def process_fred_vintage_observation(cursor, payload):
    value = payload.get("value")
    cursor.execute(
        "INSERT INTO risk_indicator_observation_vintage "
        "(series_id,observation_date,realtime_start,realtime_end,value,is_missing,source_name,retrieved_at) "
        "VALUES (%s,%s,%s,%s,%s,%s,'ALFRED',%s) AS new "
        "ON DUPLICATE KEY UPDATE realtime_end=new.realtime_end,value=new.value,"
        "is_missing=new.is_missing,retrieved_at=new.retrieved_at",
        (payload["series_id"], payload["observation_date"], payload["realtime_start"],
         payload["realtime_end"], None if value is None else Decimal(str(value)),
         1 if payload.get("is_missing") else 0, payload["retrieved_at"]),
    )


PROCESSORS = {"fred_observation": process_fred_observation, "fred_vintage_observation": process_fred_vintage_observation}


def execute_processor(cursor, name, payload):
    try:
        processor = PROCESSORS[name]
    except KeyError:
        raise ValueError("unknown direct business processor: %s" % name)
    return processor(cursor, payload)

TFF_PARTICIPANTS = ("dealer", "asset_manager", "leveraged_funds", "other_reportables", "nonreportable")
DISAGG_PARTICIPANTS = ("producer_merchant", "swap_dealer", "managed_money", "other_reportables", "nonreportable")


def _decimal_scale(table, column):
    if table == "treasury_auction_signal":
        if column == "offering_amt":
            return 2
        if column in ("bid_to_cover_ratio", "direct_bidder_pct", "indirect_bidder_pct",
                      "primary_dealer_pct", "bid_to_cover_zscore"):
            return 8
        if column == "auction_strength_score":
            return 4
    if column == "funding_pressure_score":
        return 4
    if table.startswith("sec_") and (column.endswith("_pct") or column.endswith("_score") or
                                      column == "inventory_to_revenue"):
        return 6
    if table.startswith("cftc_"):
        if "percentile" in column or column in ("signal_strength", "composite_score", "percentile_change_4w"):
            return 4
        if "zscore" in column or column.endswith("_pct_open_interest"):
            return 6
        if column.startswith("price_return_") or column == "close_price":
            return 8
    return None


def _plain_upsert(cursor, table, key_fields, values):
    values = dict(values)
    for column, value in list(values.items()):
        if isinstance(value, Decimal) and not value.is_finite():
            values[column] = None
            continue
        if table.startswith("sec_") and (
                column.endswith("_pct") or column.endswith("_score") or
                column == "inventory_to_revenue"):
            if value is not None and abs(Decimal(str(value))) > Decimal("100000"):
                values[column] = None
                continue
        scale = _decimal_scale(table, column)
        if scale is not None and value is not None:
            quantum = Decimal("1").scaleb(-scale)
            values[column] = Decimal(str(value)).quantize(quantum, rounding=ROUND_HALF_UP)
    columns = list(values)
    updates = [x for x in columns if x not in key_fields]
    sql = "INSERT INTO `%s` (%s) VALUES (%s) AS new ON DUPLICATE KEY UPDATE %s" % (
        table, ",".join("`%s`" % x for x in columns), ",".join(["%s"] * len(columns)),
        ",".join("`%s`=new.`%s`" % (x, x) for x in updates),
    )
    cursor.execute(sql, tuple(values[x] for x in columns))


def _percentile(values, current):
    if current is None or not values:
        return None
    return Decimal(sum(1 for x in values if x <= current)) * Decimal("100") / Decimal(len(values))


def _zscore(values, current):
    if current is None or len(values) < 2:
        return None
    nums = [Decimal(str(x)) for x in values]
    mean = sum(nums) / Decimal(len(nums))
    variance = sum((x - mean) ** 2 for x in nums) / Decimal(len(nums))
    std = variance.sqrt()
    return None if not std else (Decimal(str(current)) - mean) / std


def _cftc_extreme_and_signal(cursor, position):
    keys = (position["report_date"], position["asset_code"], position["participant_type"])
    windows = ((52, "52w"), (156, "3y"), (260, "5y"))
    extreme = {
        "report_date": keys[0], "asset_code": keys[1], "participant_type": keys[2],
        "net_position": position.get("net_position"),
        "net_pct_open_interest": position.get("net_pct_open_interest"),
        "source_crawled_at": position.get("source_crawled_at"),
    }
    histories = {}
    for limit, label in windows:
        cursor.execute(
            "SELECT net_position FROM cftc_positioning WHERE asset_code=%s AND participant_type=%s "
            "AND report_date<=%s AND net_position IS NOT NULL ORDER BY report_date DESC LIMIT %s" % ("%s", "%s", "%s", limit),
            (keys[1], keys[2], keys[0]),
        )
        vals = [row["net_position"] for row in cursor.fetchall()]
        histories[label] = vals
        extreme["observations_%s" % label] = len(vals)
        extreme["percentile_%s" % label] = _percentile(vals, position.get("net_position"))
        extreme["zscore_%s" % label] = _zscore(vals, position.get("net_position"))
    _plain_upsert(cursor, "cftc_positioning_extreme", ("report_date", "asset_code", "participant_type"), extreme)

    pct = extreme.get("percentile_3y") if extreme.get("observations_3y", 0) >= 52 else extreme.get("percentile_52w")
    z = extreme.get("zscore_3y") if extreme.get("observations_3y", 0) >= 52 else extreme.get("zscore_52w")
    enough = extreme.get("observations_52w", 0) >= 26
    if not enough or pct is None:
        crowd = "insufficient_history"
    elif pct >= 90:
        crowd = "crowded_long"
    elif pct <= 10:
        crowd = "crowded_short"
    else:
        crowd = "neutral"
    net, change = position.get("net_position"), position.get("net_weekly_change")
    long_change, short_change = position.get("long_weekly_change"), position.get("short_weekly_change")
    if change is None:
        flow = "neutral"
    elif long_change is not None and short_change is not None and long_change > 0 and short_change <= 0:
        flow = "bullish_building"
    elif long_change is not None and short_change is not None and short_change > 0 and long_change <= 0:
        flow = "bearish_building"
    elif net is not None and net < 0 and change > 0:
        flow = "short_covering"
    elif net is not None and net > 0 and change < 0:
        flow = "long_liquidation"
    else:
        flow = "neutral"
    signal = crowd if crowd not in ("neutral", "insufficient_history") else flow
    if signal == "neutral" and crowd == "insufficient_history":
        signal = "insufficient_history"
    strength = None
    if pct is not None:
        strength = min(Decimal("100"), abs(Decimal(str(pct)) - Decimal("50")) * Decimal("2"))
    _plain_upsert(cursor, "cftc_position_signal", ("report_date", "asset_code", "participant_type"), {
        "report_date": keys[0], "asset_code": keys[1], "participant_type": keys[2],
        "net_position": net, "net_weekly_change": change,
        "reference_percentile": pct, "reference_zscore": z,
        "crowding_signal": crowd, "flow_signal": flow, "position_signal": signal,
        "signal_strength": strength, "source_crawled_at": position.get("source_crawled_at"),
    })



def _cftc_recalc_trend(cursor, report_date, asset_code, participant_type, crawled_at):
    cursor.execute(
        "SELECT p.report_date,p.net_position,e.percentile_5y,e.zscore_5y,s.crowding_signal "
        "FROM cftc_positioning p "
        "LEFT JOIN cftc_positioning_extreme e USING(report_date,asset_code,participant_type) "
        "LEFT JOIN cftc_position_signal s USING(report_date,asset_code,participant_type) "
        "WHERE p.asset_code=%s AND p.participant_type=%s AND p.report_date<=%s "
        "ORDER BY p.report_date DESC LIMIT 27",
        (asset_code, participant_type, report_date),
    )
    rows = cursor.fetchall()
    if not rows:
        return
    current = rows[0]

    def lag(column, weeks):
        return rows[weeks].get(column) if len(rows) > weeks else None

    net = current.get("net_position")
    changes = {}
    for weeks in (4, 13, 26):
        prior = lag("net_position", weeks)
        changes[weeks] = None if net is None or prior is None else net - prior
    pct_prior = lag("percentile_5y", 4)
    z_prior = lag("zscore_5y", 4)
    pct_change = None if current.get("percentile_5y") is None or pct_prior is None else current["percentile_5y"] - pct_prior
    z_change = None if current.get("zscore_5y") is None or z_prior is None else current["zscore_5y"] - z_prior
    change4, change13 = changes[4], changes[13]
    if change13 is None:
        momentum = "insufficient_history"
    elif change4 is not None and change4 > 0 and change13 > 0 and change4 * 3 > change13:
        momentum = "accelerating_long"
    elif change4 is not None and change4 >= 0 and change13 > 0:
        momentum = "decelerating_long"
    elif change4 is not None and change4 < 0 and change13 < 0 and change4 * 3 < change13:
        momentum = "accelerating_short"
    elif change4 is not None and change4 <= 0 and change13 < 0:
        momentum = "decelerating_short"
    else:
        momentum = "neutral"

    crowd = current.get("crowding_signal")
    previous = rows[1].get("crowding_signal") if len(rows) > 1 else None
    if crowd in ("crowded_long", "crowded_short"):
        weeks_in_extreme = 0
        for row in rows:
            if row.get("crowding_signal") != crowd:
                break
            weeks_in_extreme += 1
    else:
        weeks_in_extreme = 0
    if crowd == "insufficient_history":
        transition = "insufficient_history"
    elif crowd == "crowded_long" and previous != "crowded_long":
        transition = "entered_crowded_long"
    elif crowd == "crowded_short" and previous != "crowded_short":
        transition = "entered_crowded_short"
    elif previous == "crowded_long" and crowd != "crowded_long":
        transition = "exited_crowded_long"
    elif previous == "crowded_short" and crowd != "crowded_short":
        transition = "exited_crowded_short"
    elif crowd == "crowded_long":
        transition = "persisted_crowded_long"
    elif crowd == "crowded_short":
        transition = "persisted_crowded_short"
    else:
        transition = "none"
    _plain_upsert(cursor, "cftc_positioning_trend", ("report_date", "asset_code", "participant_type"), {
        "report_date": report_date, "asset_code": asset_code, "participant_type": participant_type,
        "net_position": net, "net_change_4w": changes[4], "net_change_13w": changes[13],
        "net_change_26w": changes[26], "percentile_change_4w": pct_change,
        "zscore_change_4w": z_change, "position_momentum": momentum,
        "weeks_in_extreme": weeks_in_extreme, "extreme_transition": transition,
        "source_crawled_at": crawled_at,
    })


def _cftc_price_for_report(cursor, asset_code, report_date):
    cursor.execute(
        "SELECT r.return_direction,p.price_date,p.close_price,p.crawled_at "
        "FROM market_price_reference r JOIN market_price_daily p "
        "ON p.source_code=r.source_code AND p.source_symbol=r.source_symbol "
        "WHERE r.asset_code=%s AND r.is_enabled=1 AND p.price_date<=%s "
        "AND p.price_date>=DATE_SUB(%s,INTERVAL 7 DAY) "
        "ORDER BY p.price_date DESC LIMIT 1",
        (asset_code, report_date, report_date),
    )
    return cursor.fetchone()


def _cftc_recalc_price_signal(cursor, report_date, asset_code, participant_type, crawled_at):
    cursor.execute(
        "SELECT p.net_position,p.open_interest,p.source_crawled_at,t.net_change_4w,t.net_change_13w,"
        "COALESCE(e.percentile_5y,e.percentile_3y,e.percentile_52w) AS position_percentile,s.flow_signal "
        "FROM cftc_positioning p JOIN cftc_positioning_trend t USING(report_date,asset_code,participant_type) "
        "JOIN cftc_positioning_extreme e USING(report_date,asset_code,participant_type) "
        "JOIN cftc_position_signal s USING(report_date,asset_code,participant_type) "
        "WHERE p.report_date=%s AND p.asset_code=%s AND p.participant_type=%s",
        (report_date, asset_code, participant_type),
    )
    position = cursor.fetchone()
    if not position:
        return
    cursor.execute(
        "SELECT DISTINCT report_date FROM cftc_positioning WHERE asset_code=%s AND participant_type=%s "
        "AND report_date<=%s ORDER BY report_date DESC LIMIT 13",
        (asset_code, participant_type, report_date),
    )
    report_dates = [row["report_date"] for row in cursor.fetchall()]
    prices = [_cftc_price_for_report(cursor, asset_code, value) for value in report_dates]
    current = prices[0] if prices else None
    close = current.get("close_price") if current else None
    direction = current.get("return_direction") if current else None

    def price_return(weeks):
        if close is None or direction is None or len(prices) <= weeks or not prices[weeks]:
            return None
        prior = prices[weeks].get("close_price")
        if prior in (None, 0, Decimal("0")):
            return None
        return Decimal(str(direction)) * (Decimal(str(close)) / Decimal(str(prior)) - Decimal("1"))

    r1, r4, r12 = price_return(1), price_return(4), price_return(12)
    net4 = position.get("net_change_4w")
    if r4 is None or net4 is None:
        regime, divergence = "insufficient_data", "insufficient_data"
    elif r4 > 0 and net4 > 0:
        regime, divergence = "bullish_confirmation", "none"
    elif r4 < 0 and net4 < 0:
        regime, divergence = "bearish_confirmation", "none"
    elif r4 < 0 and net4 > 0:
        regime, divergence = "bullish_divergence", "bullish_divergence"
    elif r4 > 0 and net4 < 0:
        regime, divergence = "bearish_divergence", "bearish_divergence"
    elif position.get("flow_signal") == "short_covering" and r1 is not None and r1 > 0:
        regime, divergence = "short_covering_rally", "none"
    elif position.get("flow_signal") == "long_liquidation" and r1 is not None and r1 < 0:
        regime, divergence = "long_liquidation_decline", "none"
    else:
        regime, divergence = "mixed", "none"
    oi = position.get("open_interest") or 1
    composite = None if r4 is None or net4 is None else min(
        Decimal("100"), abs(Decimal(str(r4))) * Decimal("500") +
        min(Decimal("50"), abs(Decimal(str(net4))) / Decimal(str(oi)) * Decimal("500"))
    )
    source_times = [value for value in (
        position.get("source_crawled_at"), current.get("crawled_at") if current else None, crawled_at
    ) if value]
    # PyMySQL returns DATETIME columns as datetime, while crawler payload timestamps are
    # strings. Normalize before max() so price confirmation cannot fail on mixed types.
    normalized_source_times = []
    for value in source_times:
        if isinstance(value, datetime):
            normalized_source_times.append(value)
        else:
            try:
                normalized_source_times.append(datetime.strptime(str(value)[:26], "%Y-%m-%d %H:%M:%S.%f"))
            except ValueError:
                normalized_source_times.append(datetime.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S"))
    _plain_upsert(cursor, "cftc_price_position_signal", ("report_date", "asset_code", "participant_type"), {
        "report_date": report_date, "asset_code": asset_code, "participant_type": participant_type,
        "price_date": current.get("price_date") if current else None, "close_price": close,
        "price_return_1w": r1, "price_return_4w": r4, "price_return_12w": r12,
        "net_position": position.get("net_position"), "net_change_4w": net4,
        "net_change_13w": position.get("net_change_13w"),
        "position_percentile": position.get("position_percentile"),
        "price_position_regime": regime, "divergence_signal": divergence,
        "composite_score": composite, "source_crawled_at": max(normalized_source_times) if normalized_source_times else None,
    })


def process_market_price(cursor, payload):
    values = dict(payload)
    _plain_upsert(cursor, "market_price_daily", ("source_code", "source_symbol", "price_date"), values)
    cursor.execute(
        "SELECT asset_code FROM market_price_reference WHERE source_code=%s AND source_symbol=%s AND is_enabled=1",
        (values["source_code"], values["source_symbol"]),
    )
    reference = cursor.fetchone()
    if not reference:
        return
    cursor.execute(
        "SELECT report_date,participant_type FROM cftc_positioning WHERE asset_code=%s "
        "AND report_date BETWEEN %s AND DATE_ADD(%s,INTERVAL 7 DAY)",
        (reference["asset_code"], values["price_date"], values["price_date"]),
    )
    for row in cursor.fetchall():
        _cftc_recalc_price_signal(cursor, row["report_date"], reference["asset_code"], row["participant_type"], values.get("crawled_at"))

def process_cftc_position(cursor, payload):
    source = payload["source_report"]
    code = payload["cftc_contract_market_code"]
    cursor.execute(
        "SELECT asset_code FROM cftc_contract_reference WHERE source_report=%s "
        "AND cftc_contract_market_code=%s AND is_enabled=1",
        (source, code),
    )
    ref = cursor.fetchone()
    if not ref:
        return
    participants = TFF_PARTICIPANTS if source == "tff" else DISAGG_PARTICIPANTS
    oi = payload.get("open_interest_all") or 0
    for participant in participants:
        long_value = payload.get(participant + "_long")
        short_value = payload.get(participant + "_short")
        spread_value = payload.get(participant + "_spreading")
        long_change = payload.get("change_" + participant + "_long")
        short_change = payload.get("change_" + participant + "_short")
        spread_change = payload.get("change_" + participant + "_spreading")
        net = None if long_value is None or short_value is None else long_value - short_value
        net_change = None if long_change is None or short_change is None else long_change - short_change
        net_pct = None if not oi or net is None else Decimal(net) * Decimal("100") / Decimal(oi)
        position = {
            "report_date": payload["report_date"], "asset_code": ref["asset_code"],
            "participant_type": participant, "source_report": source,
            "cftc_contract_market_code": code,
            "market_and_exchange_name": payload["market_and_exchange_name"],
            "open_interest": oi, "long_position": long_value, "short_position": short_value,
            "spreading_position": spread_value, "net_position": net,
            "long_weekly_change": long_change, "short_weekly_change": short_change,
            "spreading_weekly_change": spread_change, "net_weekly_change": net_change,
            "long_pct_open_interest": payload.get("pct_open_interest_" + participant + "_long"),
            "short_pct_open_interest": payload.get("pct_open_interest_" + participant + "_short"),
            "spreading_pct_open_interest": payload.get("pct_open_interest_" + participant + "_spreading"),
            "net_pct_open_interest": net_pct,
            "trader_count_long": payload.get("traders_" + participant + "_long"),
            "trader_count_short": payload.get("traders_" + participant + "_short"),
            "trader_count_spreading": payload.get("traders_" + participant + "_spreading"),
            "source_crawled_at": payload.get("crawled_at"),
        }
        _plain_upsert(cursor, "cftc_positioning", ("report_date", "asset_code", "participant_type"), position)
        _cftc_extreme_and_signal(cursor, position)
        _cftc_recalc_trend(cursor, position["report_date"], position["asset_code"], participant, position.get("source_crawled_at"))
        _cftc_recalc_price_signal(cursor, position["report_date"], position["asset_code"], participant, position.get("source_crawled_at"))


PROCESSORS["cftc_position"] = process_cftc_position
PROCESSORS["market_price"] = process_market_price

HAWKISH_TERMS = ("inflation remains elevated", "upside risks to inflation", "higher for longer", "restrictive", "rate hike", "raise rates", "tightening", "not yet confident", "inflationary pressure")
DOVISH_TERMS = ("rate cut", "lower rates", "disinflation", "downside risks", "labor market weakening", "economic slowdown", "policy easing", "less restrictive", "inflation has eased")


def process_fed_meeting(cursor, p):
    cursor.execute("SELECT fed_funds_effective_rate,real_rate_10y,spread_2s10s FROM macro_interest_rate WHERE observation_date<=%s ORDER BY observation_date DESC LIMIT 1", (p["meeting_end_date"],))
    rate = cursor.fetchone() or {}
    cursor.execute("SELECT effective_rate FROM fed_policy_stance WHERE meeting_end_date<%s AND effective_rate IS NOT NULL ORDER BY meeting_end_date DESC LIMIT 1", (p["meeting_end_date"],))
    prev = cursor.fetchone() or {}
    eff, previous = rate.get("fed_funds_effective_rate"), prev.get("effective_rate")
    change = None if eff is None or previous is None else (eff - previous) * 100
    action = "unknown" if change is None else ("hike" if change > 0.1 else "cut" if change < -0.1 else "hold")
    real = rate.get("real_rate_10y")
    stance = "unknown" if eff is None else ("hawkish" if action == "hike" or (real is not None and real >= Decimal("1.5")) else "dovish" if action == "cut" or (real is not None and real < 0) else "neutral")
    score = None if eff is None else max(Decimal("-100"), min(Decimal("100"), (change or 0) * 2 + (real or 0) * 12))
    _plain_upsert(cursor, "fed_policy_stance", ("meeting_id",), {
        "meeting_id": p["meeting_id"], "meeting_end_date": p["meeting_end_date"], "has_sep": p.get("has_sep", 0),
        "effective_rate": eff, "previous_effective_rate": previous, "rate_change_bps": change,
        "real_rate_10y": real, "spread_2s10s": rate.get("spread_2s10s"), "policy_action": action,
        "policy_stance": stance, "stance_score": score, "confidence": "low" if previous is None else "medium",
        "rationale": "量化代理：政策利率动作、10年实际利率及2s10s期限利差", "source_max_crawled_at": p.get("crawled_at"),
    })


def _num(text):
    if text is None:
        return None
    import re
    match = re.search(r"-?\d+(?:\.\d+)?", str(text).replace("–", "-").replace("—", "-"))
    return Decimal(match.group()) if match else None


def process_fed_projection(cursor, p):
    summary = p.get("summary") or {}
    rows = summary.get("rows") or []
    if len(rows) < 3:
        return
    header = rows[1]
    by_label = {str(row[0]).strip(): row for row in rows[2:] if row}
    metrics = {
        "fed_funds_median": by_label.get("Federal funds rate"), "real_gdp_median": by_label.get("Change in real GDP"),
        "unemployment_median": by_label.get("Unemployment rate"), "pce_inflation_median": by_label.get("PCE inflation"),
    }
    core_key = next((k for k in by_label if k.startswith("Core PCE inflation")), None)
    metrics["core_pce_median"] = by_label.get(core_key) if core_key else None
    previous_path = None
    for index, target in enumerate(header[1:], 1):
        if not target:
            continue
        values = {name: _num(row[index]) if row and len(row) > index else None for name, row in metrics.items()}
        rate = values["fed_funds_median"]
        cursor.execute("SELECT fed_funds_median FROM fed_rate_projection WHERE projection_date<%s AND target_period=%s ORDER BY projection_date DESC LIMIT 1", (p["projection_date"], target))
        prior_row = cursor.fetchone() or {}
        prior = prior_row.get("fed_funds_median")
        revision = None if rate is None or prior is None else (rate - prior) * 100
        path_change = None if rate is None or previous_path is None else (rate - previous_path) * 100
        direction = "unknown" if path_change is None else "hike" if path_change > 0.1 else "cut" if path_change < -0.1 else "flat"
        year = int(target) if str(target).isdigit() and len(str(target)) == 4 else None
        row_values = {"projection_date": p["projection_date"], "target_period": target, "target_year": year,
                      "prior_projection_rate": prior, "revision_bps": revision, "path_change_bps": path_change,
                      "path_direction": direction, "source_max_crawled_at": p.get("crawled_at")}
        row_values.update(values)
        _plain_upsert(cursor, "fed_rate_projection", ("projection_date", "target_period"), row_values)
        previous_path = rate


def process_fed_speech(cursor, p):
    text = (p.get("title", "") + " " + p.get("content", "")).lower()
    hawk = [term for term in HAWKISH_TERMS if term in text]
    dove = [term for term in DOVISH_TERMS if term in text]
    balance = len(hawk) - len(dove)
    stance = "hawkish" if balance > 0 else "dovish" if balance < 0 else "neutral"
    relevance = "high" if len(hawk) + len(dove) >= 3 else "medium" if hawk or dove else "low"
    confidence = "high" if abs(balance) >= 3 else "medium" if balance else "low"
    _plain_upsert(cursor, "fed_speech_signal", ("speech_id",), {
        "speech_id": p["speech_id"], "speech_date": p["speech_date"], "speaker_name": p.get("speaker_name"),
        "title": p["title"], "hawkish_score": len(hawk), "dovish_score": len(dove), "balance_score": balance,
        "stance": stance, "policy_relevance": relevance, "matched_hawkish_terms": ", ".join(hawk) or None,
        "matched_dovish_terms": ", ".join(dove) or None, "confidence": confidence,
        "source_max_crawled_at": p.get("crawled_at"),
    })


def process_fed_event(cursor, p):
    from datetime import date as date_type
    text = (p.get("event_type", "") + " " + p.get("title", "")).lower()
    if "fomc" in text or "federal open market" in text:
        category, risk = "fomc", 95
    elif "minute" in text:
        category, risk = "minutes", 85
    elif "financial stability" in text:
        category, risk = "financial_stability", 80
    elif "speech" in text or p.get("speaker_name"):
        category, risk = "speech", 55
    elif "credit" in text:
        category, risk = "bank_credit", 65
    elif "rate" in text or "foreign exchange" in text:
        category, risk = "rates_fx", 65
    else:
        category, risk = "other", 35
    event_date = datetime.strptime(str(p["event_date"])[:10], "%Y-%m-%d").date()
    today = date_type.today()
    _plain_upsert(cursor, "fed_policy_risk_window", ("event_id",), {
        "event_id": p["event_id"], "event_date": event_date, "event_time_text": p.get("event_time_text"),
        "title": p["title"], "event_category": category,
        "risk_level": "high" if risk >= 80 else "medium" if risk >= 50 else "low", "risk_score": risk,
        "expected_asset_impact": "可能影响美元、利率、黄金和风险资产波动", "is_future": event_date >= today,
        "days_to_event": (event_date - today).days, "source_max_crawled_at": p.get("crawled_at"),
    })


PROCESSORS.update({"fed_meeting": process_fed_meeting, "fed_projection": process_fed_projection,
                   "fed_speech": process_fed_speech, "fed_event": process_fed_event})


def _treasury_week_recalc(cursor, observation_date, crawled_at):
    day = datetime.strptime(str(observation_date)[:10], "%Y-%m-%d").date()
    week_start = day - timedelta(days=day.weekday())
    week_end = week_start + timedelta(days=6)
    cursor.execute(
        "SELECT * FROM treasury_liquidity WHERE observation_date BETWEEN %s AND %s ORDER BY observation_date",
        (week_start, week_end),
    )
    rows = cursor.fetchall()
    if not rows:
        return
    balances = [row for row in rows if row.get("tga_closing_balance") is not None]
    first_balance = balances[0]["tga_closing_balance"] if balances else None
    last_balance = balances[-1]["tga_closing_balance"] if balances else None
    tga_change = None if first_balance is None or last_balance is None else last_balance - first_balance

    def total(column):
        values = [Decimal(str(row[column])) for row in rows if row.get(column) is not None]
        return sum(values, Decimal("0")) if values else None

    bill_i, bill_r = total("bill_issuance"), total("bill_redemption")
    note_i, note_r = total("note_issuance"), total("note_redemption")
    bond_i, bond_r = total("bond_issuance"), total("bond_redemption")
    bill_net, note_net, bond_net = total("bill_net_issuance"), total("note_net_issuance"), total("bond_net_issuance")
    total_net = total("marketable_net_issuance")
    coupon_net = None if note_net is None and bond_net is None else (note_net or Decimal("0")) + (bond_net or Decimal("0"))
    cursor.execute(
        "SELECT SUM(offering_amt) AS value FROM treasury_auction_signal "
        "WHERE is_long_duration=1 AND auction_date BETWEEN %s AND %s",
        (week_start, week_end),
    )
    supply_row = cursor.fetchone() or {}
    long_supply = supply_row.get("value")
    score = Decimal("50")
    if tga_change is not None:
        score += Decimal(str(tga_change)) / Decimal("10000")
    if total_net is not None:
        score += Decimal(str(total_net)) / Decimal("25000")
    if long_supply is not None:
        score += Decimal(str(long_supply)) / Decimal("10000000000")
    score = max(Decimal("0"), min(Decimal("100"), score))
    level = "high" if score >= 65 else "medium" if score >= 45 else "low"
    _plain_upsert(cursor, "treasury_funding_pressure", ("week_start_date",), {
        "week_start_date": week_start, "week_end_date": max(row["observation_date"] for row in rows),
        "tga_start_balance": first_balance, "tga_end_balance": last_balance, "tga_change": tga_change,
        "bill_issuance": bill_i, "bill_redemption": bill_r, "bill_net_issuance": bill_net,
        "note_issuance": note_i, "note_redemption": note_r, "note_net_issuance": note_net,
        "bond_issuance": bond_i, "bond_redemption": bond_r, "bond_net_issuance": bond_net,
        "coupon_net_issuance": coupon_net, "total_marketable_net_issuance": total_net,
        "long_duration_auction_supply": long_supply, "funding_pressure_score": score,
        "funding_pressure_level": level, "source_max_crawled_at": crawled_at,
    })


def _treasury_liquidity_recalc(cursor, observation_date, crawled_at):
    cursor.execute("SELECT * FROM treasury_liquidity WHERE observation_date=%s", (observation_date,))
    row = cursor.fetchone() or {}
    tga = row.get("tga_closing_balance")
    cursor.execute("SELECT tga_closing_balance FROM treasury_liquidity WHERE observation_date<%s AND tga_closing_balance IS NOT NULL ORDER BY observation_date DESC LIMIT 20", (observation_date,))
    history = [x["tga_closing_balance"] for x in cursor.fetchall()]
    daily = None if tga is None or not history else tga - history[0]
    d5 = None if tga is None or len(history) < 5 else tga - history[4]
    d20 = None if tga is None or len(history) < 20 else tga - history[19]
    effect = None if daily is None else -daily
    signal = "unknown" if effect is None else "injection" if effect > 5000 else "drain" if effect < -5000 else "neutral"
    _plain_upsert(cursor, "treasury_liquidity", ("observation_date",), {
        "observation_date": observation_date, "tga_daily_change": daily, "tga_5d_change": d5,
        "tga_20d_change": d20, "liquidity_effect": effect, "liquidity_signal": signal,
        "source_max_crawled_at": crawled_at,
    })
    _treasury_week_recalc(cursor, observation_date, crawled_at)


def process_treasury_cash(cursor, p):
    _plain_upsert(cursor, "treasury_liquidity", ("observation_date",), {
        "observation_date": p["record_date"], "tga_closing_balance": p.get("close_today_bal"),
        "source_max_crawled_at": p.get("crawled_at"),
    })
    _treasury_liquidity_recalc(cursor, p["record_date"], p.get("crawled_at"))


def process_treasury_debt(cursor, p):
    issuance = Decimal(str(p.get("marketable_debt_issuance") or 0))
    redemption = Decimal(str(p.get("marketable_debt_redemption") or 0))
    fields = {
        "observation_date": p["record_date"],
        "marketable_debt_issuance": issuance, "marketable_debt_redemption": redemption,
        "marketable_net_issuance": issuance - redemption,
        "source_max_crawled_at": p.get("crawled_at"),
    }
    for bucket in ("bill", "note", "bond"):
        issued = Decimal(str(p.get(bucket + "_issuance") or 0))
        redeemed = Decimal(str(p.get(bucket + "_redemption") or 0))
        fields[bucket + "_issuance"] = issued
        fields[bucket + "_redemption"] = redeemed
        fields[bucket + "_net_issuance"] = issued - redeemed
    _plain_upsert(cursor, "treasury_liquidity", ("observation_date",), fields)
    _treasury_week_recalc(cursor, p["record_date"], p.get("crawled_at"))

def _duration_bucket(security_type, term):
    text = (str(security_type or "") + " " + str(term or "")).lower()
    if "bill" in text: return "bill"
    if any(x in text for x in ("30-year", "20-year", "bond")): return "long_coupon"
    if any(x in text for x in ("10-year", "7-year")): return "intermediate_coupon"
    if any(x in text for x in ("2-year", "3-year", "5-year", "note")): return "front_coupon"
    return "other"


def process_treasury_auction(cursor, p):
    bucket = _duration_bucket(p.get("security_type"), p.get("security_term"))
    awarded = p.get("total_awarded")
    def pct(value): return None if value is None or not awarded else Decimal(str(value)) * 100 / Decimal(str(awarded))
    btc = p.get("bid_to_cover_ratio")
    cursor.execute("SELECT bid_to_cover_ratio FROM treasury_auction_signal WHERE duration_bucket=%s AND auction_date<%s AND bid_to_cover_ratio IS NOT NULL ORDER BY auction_date DESC LIMIT 20", (bucket, p.get("auction_date")))
    hist = [x["bid_to_cover_ratio"] for x in cursor.fetchall()]
    z = _zscore(hist, btc)
    score = None if btc is None else max(Decimal("0"), min(Decimal("100"), Decimal("50") + (z or 0) * 15))
    signal = "pending" if score is None else "strong" if score >= 60 else "weak" if score < 40 else "neutral"
    _plain_upsert(cursor, "treasury_auction_signal", ("auction_id",), {
        "auction_id": p["auction_id"], "auction_date": p.get("auction_date"), "cusip": p.get("cusip"),
        "security_type": p.get("security_type"), "security_term": p.get("security_term"), "duration_bucket": bucket,
        "offering_amt": p.get("offering_amt"), "bid_to_cover_ratio": btc,
        "direct_bidder_pct": pct(p.get("direct_awarded")), "indirect_bidder_pct": pct(p.get("indirect_awarded")),
        "primary_dealer_pct": pct(p.get("primary_dealer_awarded")), "bid_to_cover_zscore": z,
        "auction_strength_score": score, "auction_signal": signal, "is_long_duration": bucket == "long_coupon",
        "source_max_crawled_at": p.get("crawled_at"),
    })
    if p.get("auction_date"):
        _treasury_week_recalc(cursor, p["auction_date"], p.get("crawled_at"))


PROCESSORS.update({"treasury_cash": process_treasury_cash, "treasury_debt": process_treasury_debt,
                   "treasury_auction": process_treasury_auction})


def _sec_period_type(fact_type, start_date, end_date, form):
    if fact_type == "instant":
        return "instant"
    if not start_date or not end_date:
        return None
    start = datetime.strptime(str(start_date)[:10], "%Y-%m-%d").date()
    end = datetime.strptime(str(end_date)[:10], "%Y-%m-%d").date()
    days = (end - start).days
    if 300 <= days <= 430 and form in ("10-K", "20-F", "40-F"): return "annual"
    if 70 <= days <= 120: return "quarter"
    if 121 <= days <= 299: return "ytd"
    return None


def _sec_yoy(cursor, cik, metric, period_end, period_type):
    offset = 4 if period_type == "quarter" else 1
    cursor.execute("SELECT value_decimal FROM sec_company_financial_metric WHERE cik=%s AND metric_code=%s AND period_type=%s AND period_end<%s ORDER BY period_end DESC LIMIT %s,1", (cik, metric, period_type, period_end, offset - 1))
    row = cursor.fetchone()
    return row.get("value_decimal") if row else None


def _sec_metric_map(cursor, taxonomy, tag):
    cursor.execute("SELECT metric_code,metric_name,fact_type,priority,sign_multiplier FROM sec_metric_mapping WHERE taxonomy=%s AND source_tag=%s AND is_enabled=1 ORDER BY priority LIMIT 1", (taxonomy, tag))
    return cursor.fetchone()


def _sec_reference(cursor, cik, fallback_ticker, company_name):
    cursor.execute("SELECT * FROM sec_company_industry_reference WHERE cik=%s AND is_enabled=1", (cik,))
    return cursor.fetchone() or {"ticker": fallback_ticker or cik, "company_name": company_name}


def _sec_period_values(cursor, cik, period_end, period_type):
    cursor.execute("SELECT metric_code,value_decimal,source_max_crawled_at FROM sec_company_financial_metric WHERE cik=%s AND period_end=%s AND period_type IN (%s,'instant')", (cik, period_end, period_type))
    rows = cursor.fetchall()
    return {row["metric_code"]: row["value_decimal"] for row in rows}, max((row.get("source_max_crawled_at") for row in rows if row.get("source_max_crawled_at")), default=None)


def _sec_recalc_signals(cursor, cik, period_end, period_type, ref):
    if period_type not in ("quarter", "annual"):
        return
    vals, crawled = _sec_period_values(cursor, cik, period_end, period_type)
    revenue = vals.get("revenue")
    inventory = vals.get("inventory")
    rev_prior = _sec_yoy(cursor, cik, "revenue", period_end, period_type)
    inv_prior = _sec_yoy(cursor, cik, "inventory", period_end, "instant")
    rev_yoy, inv_yoy = _pct(revenue, rev_prior), _pct(inventory, inv_prior)
    gap = None if rev_yoy is None or inv_yoy is None else inv_yoy - rev_yoy
    raw, wip, finished = vals.get("inventory_raw_material"), vals.get("inventory_wip"), vals.get("inventory_finished_goods")
    if inventory is None or revenue is None or inv_yoy is None or rev_yoy is None:
        inv_signal = "insufficient_data"
    elif raw is not None and finished is not None and raw > finished and gap > 5:
        inv_signal = "upstream_stocking"
    elif finished is not None and inventory and finished / inventory > Decimal("0.45") and gap > 5:
        inv_signal = "finished_goods_build"
    elif inv_yoy < -5:
        inv_signal = "destocking"
    elif gap < -5:
        inv_signal = "demand_outpacing_inventory"
    else:
        inv_signal = "balanced"
    base = {"cik":cik,"ticker":ref.get("ticker") or cik,"company_name":ref.get("company_name"),"industry_code":ref.get("industry_code"),"period_end":period_end,"period_type":period_type}
    invrow=dict(base); invrow.update({"inventory":inventory,"inventory_raw_material":raw,"inventory_wip":wip,"inventory_finished_goods":finished,"revenue":revenue,
        "inventory_yoy_pct":inv_yoy,"revenue_yoy_pct":rev_yoy,"inventory_minus_revenue_growth_pct":gap,
        "inventory_to_revenue":None if not revenue or inventory is None else inventory/revenue,
        "raw_material_share_pct":None if not inventory or raw is None else raw*100/inventory,
        "wip_share_pct":None if not inventory or wip is None else wip*100/inventory,
        "finished_goods_share_pct":None if not inventory or finished is None else finished*100/inventory,
        "inventory_signal":inv_signal,"signal_score":gap,"source_max_crawled_at":crawled})
    _plain_upsert(cursor,"sec_company_inventory_signal",("cik","period_end","period_type"),invrow)

    prior2 = None
    if rev_prior is not None:
        cursor.execute("SELECT value_decimal FROM sec_company_financial_metric WHERE cik=%s AND metric_code='revenue' AND period_type=%s AND period_end<%s ORDER BY period_end DESC LIMIT %s,1", (cik,period_type,period_end,7 if period_type=='quarter' else 1))
        rr=cursor.fetchone(); prior2=rr.get('value_decimal') if rr else None
    prior_yoy=_pct(rev_prior,prior2); accel=None if rev_yoy is None or prior_yoy is None else rev_yoy-prior_yoy
    ar, contract, rpo=vals.get('accounts_receivable'),vals.get('contract_liability'),vals.get('remaining_performance_obligation')
    ar_yoy=_pct(ar,_sec_yoy(cursor,cik,'accounts_receivable',period_end,'instant'))
    contract_yoy=_pct(contract,_sec_yoy(cursor,cik,'contract_liability',period_end,'instant'))
    rpo_yoy=_pct(rpo,_sec_yoy(cursor,cik,'remaining_performance_obligation',period_end,'instant'))
    # A near-zero prior value can produce a formally valid but economically meaningless
    # six-figure growth rate. Exclude it before calculating the composite, rather than
    # only nulling the final SQL parameter after the score has already been polluted.
    def sane_pct(value):
        return None if value is not None and abs(Decimal(str(value))) > Decimal('100000') else value
    rev_yoy, prior_yoy, accel = sane_pct(rev_yoy), sane_pct(prior_yoy), sane_pct(accel)
    ar_yoy, contract_yoy, rpo_yoy = sane_pct(ar_yoy), sane_pct(contract_yoy), sane_pct(rpo_yoy)
    score_parts = [x for x in (rev_yoy, accel, contract_yoy, rpo_yoy) if x is not None]
    score = sum(score_parts, Decimal('0')) / Decimal(len(score_parts)) if score_parts else None
    demand='insufficient_data' if rev_yoy is None else 'accelerating' if rev_yoy>5 and (accel or 0)>2 else 'expanding' if rev_yoy>3 else 'contracting' if rev_yoy<-3 else 'slowing' if (accel or 0)<-2 else 'stable'
    d=dict(base); d.update({'revenue':revenue,'revenue_yoy_pct':rev_yoy,'revenue_prior_yoy_pct':prior_yoy,'revenue_acceleration_pct':accel,'accounts_receivable':ar,'accounts_receivable_yoy_pct':ar_yoy,'contract_liability':contract,'contract_liability_yoy_pct':contract_yoy,'remaining_performance_obligation':rpo,'rpo_yoy_pct':rpo_yoy,'demand_score':score,'demand_signal':demand,'source_max_crawled_at':crawled})
    _plain_upsert(cursor,'sec_company_demand_signal',('cik','period_end','period_type'),d)

    capex=vals.get('capex'); capex_prior=_sec_yoy(cursor,cik,'capex',period_end,period_type); capex_yoy=_pct(capex,capex_prior)
    ocf=vals.get('operating_cash_flow'); fcf=None if ocf is None or capex is None else ocf-capex
    cap_signal='insufficient_data' if capex_yoy is None else 'capex_acceleration' if capex_yoy>20 else 'capex_expansion' if capex_yoy>5 else 'capex_contraction' if capex_yoy<-10 else 'capex_deceleration' if capex_yoy<0 else 'capex_stable'
    c=dict(base); c.update({'ai_infrastructure_flag':ref.get('ai_infrastructure_flag',0),'cloud_capex_flag':ref.get('cloud_capex_flag',0),'revenue':revenue,'capex':capex,'capex_yoy_pct':capex_yoy,'capex_prior_yoy_pct':None,'capex_acceleration_pct':None,'capex_to_revenue_pct':None if not revenue or capex is None else capex*100/revenue,'ppe_net':vals.get('ppe_net'),'ppe_yoy_pct':_pct(vals.get('ppe_net'),_sec_yoy(cursor,cik,'ppe_net',period_end,'instant')),'operating_cash_flow':ocf,'free_cash_flow':fcf,'free_cash_flow_margin_pct':None if not revenue or fcf is None else fcf*100/revenue,'capex_cycle_score':capex_yoy,'capex_cycle_signal':cap_signal,'source_max_crawled_at':crawled})
    _plain_upsert(cursor,'sec_capex_cycle_signal',('cik','period_end','period_type'),c)



def _median(values):
    values = sorted(Decimal(str(value)) for value in values if value is not None)
    if not values:
        return None
    middle = len(values) // 2
    return values[middle] if len(values) % 2 else (values[middle - 1] + values[middle]) / Decimal("2")


def _sec_recalc_industry(cursor, industry_code, period_end, period_type, crawled_at):
    if not industry_code:
        return
    cursor.execute(
        "SELECT d.cik,d.revenue_yoy_pct,d.revenue_acceleration_pct,d.demand_signal,"
        "i.inventory_yoy_pct,i.inventory_minus_revenue_growth_pct,i.inventory_signal,"
        "c.capex_yoy_pct,c.capex_cycle_signal "
        "FROM sec_company_demand_signal d "
        "LEFT JOIN sec_company_inventory_signal i USING(cik,period_end,period_type) "
        "LEFT JOIN sec_capex_cycle_signal c USING(cik,period_end,period_type) "
        "WHERE d.industry_code=%s AND d.period_end=%s AND d.period_type=%s",
        (industry_code, period_end, period_type),
    )
    rows = cursor.fetchall()
    if not rows:
        return
    count = Decimal(str(len(rows)))
    def average(column):
        values = [Decimal(str(row[column])) for row in rows if row.get(column) is not None]
        return sum(values, Decimal("0")) / Decimal(str(len(values))) if values else None
    def breadth(predicate):
        return sum(1 for row in rows if predicate(row)) * Decimal("100") / count
    revenue_avg = average("revenue_yoy_pct")
    revenue_median = _median(row.get("revenue_yoy_pct") for row in rows)
    acceleration = breadth(lambda row: row.get("revenue_acceleration_pct") is not None and row["revenue_acceleration_pct"] > 0)
    demand_expansion = breadth(lambda row: row.get("demand_signal") in ("accelerating", "expanding"))
    inventory_avg = average("inventory_yoy_pct")
    inventory_excess = breadth(lambda row: row.get("inventory_minus_revenue_growth_pct") is not None and row["inventory_minus_revenue_growth_pct"] > 5)
    destocking = breadth(lambda row: row.get("inventory_signal") == "destocking")
    capex_avg = average("capex_yoy_pct")
    capex_expansion = breadth(lambda row: row.get("capex_cycle_signal") in ("capex_acceleration", "capex_expansion"))
    score = sum((value for value in (revenue_avg, acceleration - 50, demand_expansion - 50, capex_expansion - 50) if value is not None), Decimal("0")) / Decimal("4")
    if len(rows) < 2:
        phase = "insufficient_data"
    elif destocking >= 50:
        phase = "destocking"
    elif revenue_avg is not None and revenue_avg < -3:
        phase = "contraction"
    elif revenue_avg is not None and revenue_avg > 8 and inventory_excess >= 50:
        phase = "overheating"
    elif revenue_avg is not None and revenue_avg > 3 and acceleration >= 50:
        phase = "expansion"
    elif acceleration >= 50 and demand_expansion >= 50:
        phase = "recovery"
    elif acceleration < 40 or demand_expansion < 40:
        phase = "slowdown"
    else:
        phase = "mixed"
    _plain_upsert(cursor, "sec_industry_cycle_signal", ("industry_code", "period_end", "period_type"), {
        "industry_code": industry_code, "period_end": period_end, "period_type": period_type,
        "company_count": len(rows), "revenue_yoy_avg_pct": revenue_avg,
        "revenue_yoy_median_pct": revenue_median, "revenue_acceleration_breadth_pct": acceleration,
        "demand_expansion_breadth_pct": demand_expansion, "inventory_yoy_avg_pct": inventory_avg,
        "inventory_excess_breadth_pct": inventory_excess, "destocking_breadth_pct": destocking,
        "capex_yoy_avg_pct": capex_avg, "capex_expansion_breadth_pct": capex_expansion,
        "industry_cycle_score": score, "industry_cycle_phase": phase,
        "source_max_crawled_at": crawled_at,
    })

def process_sec_fact(cursor, p):
    mapping=_sec_metric_map(cursor,p['taxonomy'],p['tag'])
    if not mapping or p.get('value_decimal') is None or p.get('unit')!='USD' or p.get('form') not in ('10-Q','10-K','20-F','40-F','6-K'):
        return
    period_type=_sec_period_type(mapping['fact_type'],p.get('start_date'),p.get('end_date'),p.get('form'))
    if not period_type: return
    ref=_sec_reference(cursor,p['cik'],p.get('ticker'),p.get('company_name'))
    cursor.execute("SELECT f.source_taxonomy,f.source_tag,m.priority FROM sec_company_financial_metric f LEFT JOIN sec_metric_mapping m ON m.taxonomy=f.source_taxonomy AND m.source_tag=f.source_tag AND m.metric_code=f.metric_code WHERE f.cik=%s AND f.metric_code=%s AND f.period_end=%s AND f.period_type=%s", (p['cik'],mapping['metric_code'],p['end_date'],period_type))
    existing=cursor.fetchone()
    if existing and existing.get('priority') is not None and existing['priority'] < mapping['priority']:
        return
    value=Decimal(str(p['value_decimal']))*Decimal(str(mapping['sign_multiplier']))
    metric={'cik':p['cik'],'ticker':ref.get('ticker') or p['cik'],'company_name':ref.get('company_name') or p.get('company_name'),'sector_code':ref.get('sector_code'),'industry_code':ref.get('industry_code'),'cycle_group':ref.get('cycle_group'),'metric_code':mapping['metric_code'],'period_start':p.get('start_date'),'period_end':p['end_date'],'period_type':period_type,'fiscal_year':p.get('fiscal_year'),'fiscal_period':p.get('fiscal_period'),'value_decimal':value,'unit':p['unit'],'source_taxonomy':p['taxonomy'],'source_tag':p['tag'],'source_accession_number':p.get('accession_number'),'filed_date':p.get('filed_date'),'form':p.get('form'),'is_derived':0,'source_max_crawled_at':p.get('crawled_at')}
    _plain_upsert(cursor,'sec_company_financial_metric',('cik','metric_code','period_end','period_type'),metric)
    target_type=period_type if period_type in ('quarter','annual') else None
    if target_type:
        _sec_recalc_signals(cursor,p['cik'],p['end_date'],target_type,ref)
        _sec_recalc_industry(cursor,ref.get('industry_code'),p['end_date'],target_type,p.get('crawled_at'))
    elif period_type=='instant':
        cursor.execute("SELECT DISTINCT period_type FROM sec_company_financial_metric WHERE cik=%s AND period_end=%s AND period_type IN ('quarter','annual')",(p['cik'],p['end_date']))
        for row in cursor.fetchall():
            _sec_recalc_signals(cursor,p['cik'],p['end_date'],row['period_type'],ref)
            _sec_recalc_industry(cursor,ref.get('industry_code'),p['end_date'],row['period_type'],p.get('crawled_at'))


PROCESSORS['sec_fact']=process_sec_fact

# --- Recession/systemic-risk public-source inputs ---------------------------
def process_cboe_volatility(cursor, payload):
    date_value = payload["trade_date"]
    fields = {"trade_date": date_value, "source_updated_at": payload["source_updated_at"]}
    fields.update(payload.get("values") or {})
    _plain_upsert(cursor, "market_volatility_daily", ("trade_date",), fields)
    cursor.execute(
        "SELECT vix_close,vix3m,vix6m FROM market_volatility_daily WHERE trade_date=%s",
        (date_value,),
    )
    row = cursor.fetchone() or {}
    vix, vix3m, vix6m = row.get("vix_close"), row.get("vix3m"), row.get("vix6m")
    ratio_13 = _safe_div(vix, vix3m)
    ratio_36 = _safe_div(vix3m, vix6m)
    if vix is None or vix3m is None:
        state = None
    elif vix > vix3m:
        state = "backwardation"
    elif vix6m is not None and vix3m > vix6m:
        state = "mid_curve_inversion"
    else:
        state = "contango"
    _plain_upsert(cursor, "market_volatility_daily", ("trade_date",), {
        "trade_date": date_value, "vix_vix3m_ratio": ratio_13,
        "vix3m_vix6m_ratio": ratio_36, "term_structure_state": state,
        "source_updated_at": payload["source_updated_at"],
    })


def process_us_bankruptcy(cursor, payload):
    values = dict(payload)
    period_end = values["period_end_date"]
    cursor.execute(
        "SELECT business_total FROM us_bankruptcy_statistics "
        "WHERE period_end_date=DATE_SUB(%s,INTERVAL 1 YEAR) AND period_months=%s",
        (period_end, values.get("period_months", 12)),
    )
    prior = cursor.fetchone()
    values["business_yoy_pct"] = _pct(values.get("business_total"), prior.get("business_total") if prior else None)
    _plain_upsert(cursor, "us_bankruptcy_statistics", ("period_end_date", "period_months"), values)


def process_shiller_valuation(cursor, payload):
    _plain_upsert(cursor, "shiller_market_valuation", ("observation_month",), payload)


def process_sec_guidance(cursor, payload):
    _plain_upsert(cursor, "sec_company_guidance", ("guidance_id",), payload)


PROCESSORS.update({
    "cboe_volatility": process_cboe_volatility,
    "us_bankruptcy": process_us_bankruptcy,
    "shiller_valuation": process_shiller_valuation,
    "sec_guidance": process_sec_guidance,
})
