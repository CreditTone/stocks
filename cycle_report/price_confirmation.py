# -*- coding: utf-8 -*-
from __future__ import unicode_literals

import os
from datetime import datetime

from market_data import TwelveDataClient, TwelveDataError


ASSETS = (
    ('us_growth', '纳指100', 'QQQ'),
    ('sp500', '标普500', 'SPY'),
    ('dow', '道琼斯', 'DIA'),
    ('russell2000', '罗素2000', 'IWM'),
    ('euro_stoxx50', '欧洲斯托克50', 'FEZ'),
    ('dax', '德国DAX', 'EWG'),
    ('ftse100', '英国富时100', 'EWU'),
    ('nikkei225', '日经225', 'EWJ'),
    ('hang_seng', '恒生指数', 'EWH'),
    ('csi300', '沪深300', 'ASHR'),
    ('nifty50', '印度Nifty50', 'INDA'),
    ('long_treasury', '美国长债', 'TLT'),
    ('gold', '黄金', 'XAU/USD'),
    ('broad_commodity', '综合商品', 'DBC'),
    ('usd', '美元', 'UUP'),
    ('high_yield', '高收益债', 'HYG'),
    ('btc', 'BTC', 'BTC/USD'),
)
SOURCE_SYMBOLS = {
    'us_growth': ('alpaca', 'QQQ'), 'sp500': ('alpaca', 'SPY'),
    'dow': ('alpaca', 'DIA'), 'russell2000': ('alpaca', 'IWM'),
    'euro_stoxx50': ('alpaca', 'FEZ'), 'dax': ('alpaca', 'EWG'),
    'ftse100': ('alpaca', 'EWU'), 'nikkei225': ('alpaca', 'EWJ'),
    'hang_seng': ('alpaca', 'EWH'), 'csi300': ('alpaca', 'ASHR'),
    'nifty50': ('alpaca', 'INDA'), 'long_treasury': ('alpaca', 'TLT'),
    'gold': ('twelve_data', 'XAU/USD'), 'broad_commodity': ('yahoo', 'HG=F'),
    'usd': ('alpaca', 'UUP'), 'high_yield': None,
    'btc': ('alpaca', 'BTC/USD'),
}

MACRO_CODES = {
    'us_growth': 'us_growth', 'sp500': 'us_growth', 'dow': 'us_growth',
    'russell2000': 'us_growth', 'euro_stoxx50': 'us_growth', 'dax': 'us_growth',
    'ftse100': 'us_growth', 'nikkei225': 'us_growth', 'hang_seng': 'us_growth',
    'csi300': 'us_growth', 'nifty50': 'us_growth', 'long_treasury': 'long_treasury', 'gold': 'gold',
    'broad_commodity': 'industrial_metals', 'usd': 'usd',
    'high_yield': 'high_yield', 'btc': 'btc',
}


class PriceConfirmationService(object):
    def __init__(self, repository):
        self.repo = repository

    def build(self, interval='1day', outputsize=120, report=None):
        macro = dict((x['code'], x) for x in (report or {}).get('asset_views', []))
        local = self._from_local(macro)
        local['warning'] = '价格与技术指标基于每日爬虫写入的market_price_daily计算。'
        return local

    def _from_twelve_data(self, interval, outputsize):
        symbols = [item[2] for item in ASSETS]
        client = TwelveDataClient(cache_ttl=900)
        bundle = client.analyze(symbols, interval=interval, outputsize=outputsize,
                                indicators=['macd', {'name': 'rsi', 'time_period': 14}])
        rows = []
        for code, name, symbol in ASSETS:
            rows.append(self._classify(code, name, symbol,
                client.latest(bundle['bars'].get(symbol, {})),
                client.latest(bundle['indicators']['macd'].get(symbol, {})),
                client.latest(bundle['indicators']['rsi'].get(symbol, {}))))
        return {'source': 'twelve_data', 'interval': interval,
                'generated_at': datetime.now().isoformat(timespec='seconds'), 'assets': rows}

    def _from_local(self, macro):
        rows = []
        for code, name, td_symbol in ASSETS:
            source = SOURCE_SYMBOLS.get(code)
            source_code, source_symbol = source if source else (None, None)
            prices = self.repo.price_series(source_symbol, source_code=source_code)[-420:] if source else []
            valid = [r for r in prices if r.get('adjusted_close') is not None or r.get('close_price') is not None]
            closes = [float(r.get('adjusted_close') or r.get('close_price')) for r in valid]
            if not closes:
                rows.append({'code': code, 'name': name, 'symbol': td_symbol, 'status': 'unavailable'})
                continue
            daily_rsi = rsi(closes, 14); daily_macd, daily_signal = macd(closes)
            change_20 = (closes[-1] / closes[-21] - 1) * 100 if len(closes) > 20 else None
            bar = {'datetime': str(valid[-1]['price_date']), 'close': closes[-1], 'change_20d': change_20}
            item = self._classify(code, name, td_symbol, bar,
                                  {'macd': daily_macd, 'macd_signal': daily_signal}, {'rsi': daily_rsi})
            item['proxy_symbol'] = source_symbol
            weekly_closes = aggregate_weekly(valid)
            weekly_macd, weekly_signal = macd(weekly_closes)
            weekly_rsi = rsi(weekly_closes, 14)
            weekly_change = (weekly_closes[-1] / weekly_closes[-14] - 1) * 100 if len(weekly_closes) > 13 else None
            weekly_score = technical_score(weekly_macd, weekly_signal, weekly_rsi, weekly_change)
            item['weekly'] = {'rsi': weekly_rsi, 'macd': weekly_macd,
                              'macd_signal': weekly_signal, 'change_13w': weekly_change,
                              'score': weekly_score,
                              'trend': trend_label(weekly_score)}
            macro_view = macro.get(MACRO_CODES.get(code), {})
            macro_score = float(macro_view.get('score') or 0)
            combined = round(macro_score * .45 + item['confirmation_score'] * .30 + weekly_score * .25, 1)
            item['macro_score'] = macro_score
            item['combined_score'] = combined
            item['setup'] = build_setup(valid, weekly_closes, macro_score, item['confirmation_score'], weekly_score, combined)
            rows.append(item)
        return {'source': 'local_market_price', 'interval': '1day',
                'generated_at': datetime.now().isoformat(timespec='seconds'),
                'assets': rows, 'setups': self._rank_setups(rows)}

    @staticmethod
    def _rank_setups(rows):
        ready = [x for x in rows if x.get('setup', {}).get('direction') in ('long', 'short')]
        longs = sorted((x for x in ready if x['setup']['direction'] == 'long'),
                       key=lambda x: (-x['setup']['quality_score'], x['setup']['distance_pct']))
        shorts = sorted((x for x in ready if x['setup']['direction'] == 'short'),
                        key=lambda x: (-x['setup']['quality_score'], x['setup']['distance_pct']))
        return {'long': longs[:8], 'short': shorts[:8]}

    @staticmethod
    def _classify(code, name, symbol, bar, macd_row, rsi_row):
        if not bar: return {'code': code, 'name': name, 'symbol': symbol, 'status': 'unavailable'}
        macd_value, signal, rsi_value = _value(macd_row, 'macd'), _value(macd_row, 'macd_signal'), _value(rsi_row, 'rsi')
        change = _value(bar, 'change_20d')
        score = technical_score(macd_value, signal, rsi_value, change)
        reasons = []
        if macd_value is not None and signal is not None: reasons.append('MACD%s信号线' % ('高于' if macd_value > signal else '低于'))
        if rsi_value is not None:
            if rsi_value >= 70: reasons.append('RSI进入偏热区')
            elif rsi_value <= 30: reasons.append('RSI进入超卖区')
            elif rsi_value >= 55: reasons.append('RSI动量偏强')
            elif rsi_value <= 45: reasons.append('RSI动量偏弱')
        return {'code': code, 'name': name, 'symbol': symbol, 'status': 'ok',
                'date': bar.get('datetime'), 'close': _value(bar, 'close'), 'rsi': rsi_value,
                'macd': macd_value, 'macd_signal': signal, 'change_20d': change,
                'confirmation_score': score, 'trend': trend_label(score), 'reasons': reasons}


def build_setup(rows, weekly_closes, macro_score, daily_score, weekly_score, combined):
    closes = [float(r.get('adjusted_close') or r.get('close_price')) for r in rows]
    highs = [float(r.get('high_price') or closes[i]) for i, r in enumerate(rows)]
    lows = [float(r.get('low_price') or closes[i]) for i, r in enumerate(rows)]
    close = closes[-1]; atr_value = atr(highs, lows, closes, 14)
    if not atr_value: return {'direction': 'wait', 'reason': 'ATR数据不足'}
    d20, d50 = ema(closes, 20)[-1], ema(closes, 50)[-1]
    w20 = ema(weekly_closes, 20)[-1] if len(weekly_closes) >= 20 else None
    w50 = ema(weekly_closes, 50)[-1] if len(weekly_closes) >= 50 else None
    dmacd, dsignal = macd(closes); wmacd, wsignal = macd(weekly_closes)
    daily_cross = projected_macd_cross_price(closes)
    weekly_cross = projected_macd_cross_price(weekly_closes)
    direction = 'long' if combined >= 12 and macro_score > -20 and weekly_score >= -15 else ('short' if combined <= -12 and macro_score < 20 and weekly_score <= 15 else 'wait')
    levels = {
        'daily_ema20': round(d20, 4), 'daily_ema50': round(d50, 4),
        'weekly_ema20': round(w20, 4) if w20 is not None else None,
        'weekly_ema50': round(w50, 4) if w50 is not None else None,
        'daily_macd_state': cross_state(dmacd, dsignal),
        'weekly_macd_state': cross_state(wmacd, wsignal),
        'daily_macd_trigger': round(daily_cross, 4) if daily_cross else None,
        'weekly_macd_trigger': round(weekly_cross, 4) if weekly_cross else None,
    }
    if direction == 'wait':
        return {'direction': 'wait', 'reason': '宏观综合评分与周线趋势尚未形成顺周期共振',
                'quality_score': abs(combined), 'levels': levels}
    support = min(lows[-60:]); resistance = max(highs[-60:])
    # 候选位置优先使用结构线，而不是机械地贴着现价放置。
    structural = [('日EMA20', d20), ('日EMA50', d50), ('周EMA20', w20), ('周EMA50', w50)]
    if direction == 'long':
        eligible = [(name, value) for name, value in structural if value and value < close * .997]
        if eligible:
            basis, anchor = max(eligible, key=lambda x: x[1])
        else:
            basis, anchor = '60日支撑', support
        zone_low, zone_high = anchor - .25 * atr_value, anchor + .25 * atr_value
        stop = zone_low - .75 * atr_value
        risk = max(zone_high - stop, .01); target = zone_high + 2 * risk
        distance = max(0, (close - zone_high) / close * 100)
        aligned = daily_score >= 0 and weekly_score >= 0
    else:
        eligible = [(name, value) for name, value in structural if value and value > close * 1.003]
        if eligible:
            basis, anchor = min(eligible, key=lambda x: x[1])
        else:
            basis, anchor = '60日压力', resistance
        zone_low, zone_high = anchor - .25 * atr_value, anchor + .25 * atr_value
        stop = zone_high + .75 * atr_value
        risk = max(stop - zone_low, .01); target = zone_low - 2 * risk
        distance = max(0, (zone_low - close) / close * 100)
        aligned = daily_score <= 0 and weekly_score <= 0
    quality = round(min(100, abs(macro_score)*.45 + abs(weekly_score)*.30 + abs(daily_score)*.25 + (10 if aligned else 0)), 1)
    status = '接近结构位' if distance <= 1 else ('等待回到结构位' if distance <= 6 else '距离结构位较远')
    return {'direction': direction, 'entry_low': round(zone_low, 4), 'entry_high': round(zone_high, 4),
            'entry_basis': basis, 'stop': round(stop, 4), 'target_2r': round(target, 4),
            'atr14': round(atr_value, 4), 'distance_pct': round(distance, 2),
            'quality_score': quality, 'status': status, 'levels': levels,
            'reason': '宏观、周K与日K%s；候选区围绕%s' % ('同向共振' if aligned else '方向一致但日周线尚未完全共振', basis),
            'risk_note': 'EMA和MACD触发价是动态估算；新K线形成后会变化，收盘突破失效位即取消。'}


def cross_state(macd_value, signal):
    if macd_value is None or signal is None: return '数据不足'
    return '金叉/多头' if macd_value >= signal else '死叉/空头'


def projected_macd_cross_price(values):
    """Estimate the next close that would put MACD histogram at zero."""
    if len(values) < 35: return None
    current = float(values[-1])
    def histogram(candidate):
        line, signal = macd(list(values) + [candidate])
        return line - signal if line is not None and signal is not None else None
    low, high = current * .45, current * 1.55
    fl, fh = histogram(low), histogram(high)
    if fl is None or fh is None or fl * fh > 0: return None
    for _ in range(55):
        mid = (low + high) / 2.0; fm = histogram(mid)
        if abs(fm) < 1e-10: return mid
        if fl * fm <= 0: high = mid
        else: low, fl = mid, fm
    return (low + high) / 2.0


def aggregate_weekly(rows):
    by_week = {}
    for row in rows:
        d = row['price_date']; key = d.isocalendar()[:2]
        by_week[key] = float(row.get('adjusted_close') or row.get('close_price'))
    return [by_week[k] for k in sorted(by_week)]


def atr(highs, lows, closes, period=14):
    if len(closes) <= period: return None
    values = []
    for i in range(1, len(closes)):
        values.append(max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1])))
    return sum(values[-period:]) / period


def technical_score(macd_value, signal, rsi_value, change):
    score = 0
    if macd_value is not None and signal is not None: score += 35 if macd_value > signal else -35
    if rsi_value is not None:
        if rsi_value >= 70: score -= 15
        elif rsi_value <= 30: score += 15
        elif rsi_value >= 55: score += 10
        elif rsi_value <= 45: score -= 10
    if change is not None: score += max(-20, min(20, change * 2))
    return round(max(-100, min(100, score)), 1)


def trend_label(score):
    return '确认偏多' if score >= 20 else ('确认偏空' if score <= -20 else '趋势中性')


def _value(row, key):
    try:
        value = (row or {}).get(key); return float(value) if value is not None else None
    except (TypeError, ValueError): return None


def ema(values, period):
    if not values: return []
    alpha = 2.0 / (period + 1); result = [values[0]]
    for value in values[1:]: result.append(alpha * value + (1-alpha) * result[-1])
    return result


def macd(values):
    if len(values) < 26: return None, None
    fast, slow = ema(values, 12), ema(values, 26); line = [a-b for a,b in zip(fast, slow)]
    signal = ema(line, 9); return line[-1], signal[-1]


def rsi(values, period=14):
    if len(values) <= period: return None
    gains, losses = [], []
    for a,b in zip(values[-period-1:-1], values[-period:]):
        change=b-a; gains.append(max(0,change)); losses.append(max(0,-change))
    avg_gain=sum(gains)/period; avg_loss=sum(losses)/period
    if avg_loss == 0: return 100.0
    return 100 - 100/(1+avg_gain/avg_loss)
