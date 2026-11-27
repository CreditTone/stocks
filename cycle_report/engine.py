# -*- coding: utf-8 -*-
"""Transparent, rules-based global cycle classifier.

Scores use a -100..100 scale. Positive growth/inflation means acceleration;
positive liquidity means easing; positive policy means dovish/easing; positive
risk means risk appetite is healthy. The report preserves evidence so every
conclusion can be audited instead of relying on an opaque LLM opinion.
"""
from __future__ import unicode_literals

from datetime import date, datetime
from decimal import Decimal


def number(value):
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def clamp(value, low=-100, high=100):
    return max(low, min(high, round(float(value), 1)))


def first_value(rows, field):
    for row in rows:
        value = number(row.get(field))
        if value is not None:
            return value, row.get('observation_date')
    return None, None


def trend(rows, field, lag=3):
    values = [(number(r.get(field)), r.get('observation_date')) for r in rows]
    values = [(v, d) for v, d in values if v is not None]
    if len(values) <= lag:
        return None
    return values[0][0] - values[lag][0]


def json_safe(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, dict):
        return dict((k, json_safe(v)) for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    return value


def evidence(label, value, date_value, impact, note):
    return {
        'label': label, 'value': value, 'date': date_value,
        'impact': impact, 'note': note,
    }


class GlobalCycleEngine(object):
    def __init__(self, repository):
        self.repo = repository

    def build(self, report_date=None):
        report_date = report_date or date.today()
        rows = dict((name, self.repo.latest_rows(name, as_of=report_date)) for name in (
            'rates', 'inflation', 'labor', 'activity', 'financial', 'money'))
        dimensions = {
            'growth': self._growth(rows),
            'inflation': self._inflation(rows),
            'liquidity': self._liquidity(rows),
            'policy': self._policy(rows, report_date),
            'risk': self._risk(rows),
        }
        regime = self._regime(dimensions)
        cftc = self.repo.latest_cftc_signals(report_date)
        assets = self._asset_views(dimensions, regime, cftc)
        freshness = self.repo.freshness(report_date)
        confidence = self._confidence(dimensions, freshness, report_date)
        risks = self.repo.upcoming_risks(report_date)
        summary = self._summary(regime, dimensions)
        return json_safe({
            'report_date': report_date.isoformat(),
            'generated_at': datetime.now().isoformat(timespec='seconds'),
            'regime': regime,
            'confidence': confidence,
            'summary': summary,
            'dimensions': dimensions,
            'asset_views': assets,
            'risk_windows': risks,
            'positioning': self._positioning(cftc),
            'freshness': freshness,
            'methodology': {
                'version': '1.0.0',
                'principle': '增长×通胀确定象限，流动性、政策和风险偏好用于修正资产倾向。',
                'disclaimer': '这是数据驱动的研究框架，不是保证收益的交易指令。',
            },
        })

    def _growth(self, rows):
        score, items = 0, []
        ip_yoy, ip_date = first_value(rows['activity'], 'industrial_production_yoy_pct')
        ip_mom, _ = first_value(rows['activity'], 'industrial_production_mom_pct')
        payroll, payroll_date = first_value(rows['labor'], 'nonfarm_payrolls_change')
        unemployment, u_date = first_value(rows['labor'], 'unemployment_rate')
        u_trend = trend(rows['labor'], 'unemployment_rate', 3)
        if ip_yoy is not None:
            impact = clamp(ip_yoy * 14)
            score += impact * .4
            items.append(evidence('工业生产同比', ip_yoy, ip_date, impact, '正值代表实体生产扩张'))
        if ip_mom is not None:
            impact = clamp(ip_mom * 70)
            score += impact * .2
            items.append(evidence('工业生产环比', ip_mom, ip_date, impact, '短周期增长动量'))
        if payroll is not None:
            impact = clamp((payroll - 100) / 2)
            score += impact * .25
            items.append(evidence('非农新增就业(千人)', payroll, payroll_date, impact, '100千人为中性锚'))
        if unemployment is not None:
            impact = clamp((4.5 - unemployment) * 30 - (u_trend or 0) * 35)
            score += impact * .15
            items.append(evidence('失业率', unemployment, u_date, impact, '失业率上升压低增长评分'))
        return self._dimension('增长动量', score, items, '加速', '放缓')

    def _inflation(self, rows):
        score, items = 0, []
        metrics = [
            ('核心CPI同比', 'core_cpi_yoy_pct', 2.0, .25),
            ('CPI同比', 'cpi_yoy_pct', 2.0, .20),
            ('核心PCE同比', 'core_pce_yoy_pct', 2.0, .25),
            ('PPI同比', 'ppi_yoy_pct', 2.0, .15),
        ]
        weight_used = 0
        for label, field, anchor, weight in metrics:
            value, observed = first_value(rows['inflation'], field)
            if value is not None:
                impact = clamp((value - anchor) * 30)
                score += impact * weight
                weight_used += weight
                items.append(evidence(label, value, observed, impact, '相对2%通胀锚的压力'))
        breakeven, observed = first_value(rows['rates'], 'breakeven_inflation_10y')
        if breakeven is not None:
            impact = clamp((breakeven - 2.2) * 45)
            score += impact * .15
            weight_used += .15
            items.append(evidence('10年盈亏平衡通胀', breakeven, observed, impact, '市场长期通胀预期'))
        if weight_used:
            score = score / weight_used
        return self._dimension('通胀动量', score, items, '升温', '降温')

    def _liquidity(self, rows):
        score, items = 0, []
        bank, observed = first_value(rows['money'], 'bank_credit_yoy_pct')
        hy, hy_date = first_value(rows['financial'], 'high_yield_oas')
        nfci, nfci_date = first_value(rows['financial'], 'nfci')
        curve, curve_date = first_value(rows['rates'], 'spread_2s10s')
        if bank is not None:
            impact = clamp((bank - 3) * 12)
            score += impact * .35
            items.append(evidence('银行信贷同比', bank, observed, impact, '信贷扩张支持流动性'))
        if hy is not None:
            impact = clamp((4.5 - hy) * 22)
            score += impact * .30
            items.append(evidence('高收益债OAS', hy, hy_date, impact, '利差越窄，融资环境越宽松'))
        if nfci is not None:
            impact = clamp(-nfci * 80)
            score += impact * .20
            items.append(evidence('芝加哥金融条件指数', nfci, nfci_date, impact, '负值通常代表条件偏宽松'))
        if curve is not None:
            impact = clamp(curve * 35)
            score += impact * .15
            items.append(evidence('2s10s期限利差', curve, curve_date, impact, '曲线正常化改善中期流动性信号'))
        return self._dimension('流动性', score, items, '宽松', '收紧')

    def _policy(self, rows, report_date):
        score, items = 0, []
        fed = self.repo.latest_fed_stance(report_date)
        if fed:
            stance = number(fed.get('stance_score'))
            if stance is not None:
                impact = clamp(-stance)
                score += impact * .55
                items.append(evidence('FOMC政策立场', fed.get('policy_stance'), fed.get('meeting_end_date'), impact, fed.get('rationale')))
        real, observed = first_value(rows['rates'], 'real_rate_10y')
        if real is not None:
            impact = clamp((1.5 - real) * 40)
            score += impact * .25
            items.append(evidence('10年实际利率', real, observed, impact, '实际利率越高，政策约束越强'))
        fedfunds, ff_date = first_value(rows['rates'], 'fed_funds_effective_rate')
        if fedfunds is not None:
            ff_trend = trend(rows['rates'], 'fed_funds_effective_rate', 20) or 0
            impact = clamp(-ff_trend * 35)
            score += impact * .20
            items.append(evidence('联邦基金利率变化', ff_trend, ff_date, impact, '负值表示降息方向'))
        return self._dimension('政策脉冲', score, items, '宽松', '收紧')

    def _risk(self, rows):
        score, items = 0, []
        hy, observed = first_value(rows['financial'], 'high_yield_oas')
        ig, ig_date = first_value(rows['financial'], 'investment_grade_oas')
        stress, stress_date = first_value(rows['financial'], 'stlouis_financial_stress')
        if hy is not None:
            impact = clamp((5.0 - hy) * 25)
            score += impact * .5
            items.append(evidence('高收益债利差', hy, observed, impact, '信用利差是风险偏好的核心温度计'))
        if ig is not None:
            impact = clamp((1.4 - ig) * 45)
            score += impact * .3
            items.append(evidence('投资级债利差', ig, ig_date, impact, '低利差反映企业融资压力较低'))
        if stress is not None:
            impact = clamp(-stress * 60)
            score += impact * .2
            items.append(evidence('圣路易斯金融压力', stress, stress_date, impact, '越高代表系统压力越大'))
        return self._dimension('风险偏好', score, items, '偏强', '偏弱')

    @staticmethod
    def _dimension(name, score, items, positive='偏强', negative='偏弱'):
        score = clamp(score)
        if score >= 25: state = positive
        elif score <= -25: state = negative
        else: state = '中性/过渡'
        return {'name': name, 'score': score, 'state': state, 'evidence': items}

    @staticmethod
    def _regime(dimensions):
        growth = dimensions['growth']['score']
        inflation = dimensions['inflation']['score']
        if growth >= 0 and inflation < 0:
            code, name, color = 'goldilocks', '金发姑娘 / 温和扩张', '#45d6a5'
        elif growth >= 0 and inflation >= 0:
            code, name, color = 'reflation', '再通胀 / 扩张后段', '#f4b860'
        elif growth < 0 and inflation >= 0:
            code, name, color = 'stagflation', '滞胀 / 增长承压', '#ff756d'
        else:
            code, name, color = 'deflation', '通缩式放缓 / 衰退交易', '#7ca6ff'
        return {'code': code, 'name': name, 'color': color, 'growth': growth, 'inflation': inflation}

    def _asset_views(self, d, regime, cftc):
        g, i = d['growth']['score'], d['inflation']['score']
        l, p, r = d['liquidity']['score'], d['policy']['score'], d['risk']['score']
        definitions = [
            ('us_growth', '美股成长/纳指', .35*g-.15*i+.25*l+.15*p+.10*r, '增长、流动性和实际利率敏感'),
            ('defensive', '防御型股票', -.15*g+.05*i-.05*l+.05*p-.10*r, '增长下行时相对占优'),
            ('long_treasury', '美国长久期国债', -.30*g-.30*i+.10*l+.25*p-.05*r, '受增长、通胀和政策方向共同影响'),
            ('cash', '短债/现金', -.10*g+.20*i-.15*l-.25*p-.05*r, '紧政策和高短端利率环境更有利'),
            ('gold', '黄金', -.10*g+.15*i+.20*l+.25*p-.10*r, '实际利率、美元流动性与避险需求驱动'),
            ('industrial_metals', '工业金属', .40*g+.30*i+.10*l+.05*p+.05*r, '全球制造业与再通胀敏感'),
            ('energy', '能源', .30*g+.40*i+.05*l, '需求周期与供给冲击共同驱动'),
            ('usd', '美元', -.15*g-.10*i-.25*l-.30*p+.20*r, '相对增长、利差与避险驱动'),
            ('btc', 'BTC/高波动流动性资产', .20*g-.10*i+.35*l+.25*p+.10*r, '全球流动性和风险偏好高度敏感'),
            ('high_yield', '高收益债', .25*g-.10*i+.25*l+.15*p+.25*r, '增长与信用条件敏感'),
        ]
        overlay = self._cftc_overlay(cftc)
        result = []
        for code, name, raw, thesis in definitions:
            position = overlay.get(code, 0)
            score = clamp(raw + position)
            if score >= 35: stance = '重点关注做多'
            elif score >= 12: stance = '偏多观察'
            elif score <= -35: stance = '重点关注做空/回避'
            elif score <= -12: stance = '偏空观察'
            else: stance = '中性等待'
            result.append({'code': code, 'name': name, 'score': score, 'stance': stance,
                           'thesis': thesis, 'positioning_adjustment': position})
        return sorted(result, key=lambda x: x['score'], reverse=True)

    @staticmethod
    def _cftc_overlay(rows):
        mapping = {'NASDAQ100': 'us_growth', 'GOLD': 'gold', 'COPPER': 'industrial_metals',
                   'WTI': 'energy', 'BRENT': 'energy', 'USD_INDEX': 'usd', 'BITCOIN': 'btc'}
        result = {}
        for row in rows:
            code = mapping.get(str(row.get('asset_code') or '').upper())
            if not code: continue
            signal = row.get('position_signal')
            delta = {'bullish_building': 8, 'short_covering': 5, 'bearish_building': -8,
                     'long_liquidation': -5, 'crowded_long': -4, 'crowded_short': 4}.get(signal, 0)
            result[code] = clamp(result.get(code, 0) + delta, -12, 12)
        return result

    @staticmethod
    def _positioning(rows):
        keep = []
        for row in rows:
            if row.get('position_signal') not in ('neutral', 'insufficient_history'):
                keep.append({k: row.get(k) for k in ('report_date','asset_code','participant_type','net_position',
                    'net_weekly_change','reference_percentile','reference_zscore','position_signal','signal_strength')})
        return keep[:20]

    @staticmethod
    def _confidence(dimensions, freshness, report_date):
        evidence_count = sum(len(v['evidence']) for v in dimensions.values())
        dates = [r.get('data_date') for r in freshness if r.get('data_date')]
        stale = sum(1 for d in dates if (report_date - d).days > 45)
        score = min(95, 45 + evidence_count * 3 - stale * 8)
        label = '高' if score >= 78 else ('中' if score >= 58 else '低')
        return {'score': score, 'label': label, 'evidence_count': evidence_count, 'stale_sources': stale}

    @staticmethod
    def _summary(regime, d):
        return ('当前主象限为%s。增长评分%s，通胀评分%s；流动性%s，政策脉冲%s，风险偏好%s。'
                '资产排序应以象限为底座，再结合仓位拥挤度和事件风险动态调整。') % (
            regime['name'], d['growth']['score'], d['inflation']['score'],
            d['liquidity']['state'], d['policy']['state'], d['risk']['state'])
