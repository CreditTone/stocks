# -*- coding: utf-8 -*-
from __future__ import unicode_literals


DIMENSION_LABELS = {
    'growth': '增长动量', 'inflation': '通胀动量', 'liquidity': '流动性',
    'policy': '政策脉冲', 'risk': '风险偏好',
}


def explain_changes(current, previous):
    if not previous:
        return {
            'baseline': True,
            'previous_date': None,
            'headline': '这是当前系统中的首份日报，将从下一份报告开始解释边际变化。',
            'items': [],
        }
    items = []
    old_regime = previous.get('regime', {})
    new_regime = current.get('regime', {})
    if old_regime.get('code') != new_regime.get('code'):
        items.append({
            'type': 'regime', 'direction': 'changed', 'importance': 'high',
            'title': '周期象限发生切换',
            'detail': '%s → %s' % (old_regime.get('name'), new_regime.get('name')),
        })
    for key, label in DIMENSION_LABELS.items():
        old = float(previous.get('dimensions', {}).get(key, {}).get('score') or 0)
        new = float(current.get('dimensions', {}).get(key, {}).get('score') or 0)
        delta = round(new - old, 1)
        if abs(delta) >= 3:
            items.append({
                'type': 'dimension', 'direction': 'up' if delta > 0 else 'down',
                'importance': 'high' if abs(delta) >= 12 else 'medium',
                'title': '%s%s' % (label, '增强' if delta > 0 else '减弱'),
                'detail': '%+.1f → %+.1f（变化%+.1f）' % (old, new, delta),
            })
    old_assets = dict((x['code'], x) for x in previous.get('asset_views', []))
    for asset in current.get('asset_views', []):
        old = old_assets.get(asset['code'])
        if not old:
            continue
        delta = round(float(asset['score']) - float(old['score']), 1)
        if old.get('stance') != asset.get('stance'):
            items.append({
                'type': 'asset', 'direction': 'up' if delta > 0 else 'down', 'importance': 'medium',
                'title': '%s观点变化' % asset['name'],
                'detail': '%s → %s，评分变化%+.1f' % (old.get('stance'), asset.get('stance'), delta),
            })
    items.sort(key=lambda x: (x['importance'] != 'high', -abs(_extract_delta(x.get('detail', '')))))
    if items:
        headline = items[0]['title'] + '；本期共识别%d项值得关注的边际变化。' % len(items)
    else:
        headline = '周期象限和主要资产倾向保持稳定，没有达到阈值的显著变化。'
    return {
        'baseline': False,
        'previous_date': previous.get('report_date'),
        'headline': headline,
        'items': items[:10],
    }


def _extract_delta(text):
    try:
        return float(text.rsplit('变化', 1)[-1].replace('）', '').replace('+', ''))
    except (ValueError, IndexError):
        return 0
