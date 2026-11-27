# -*- coding: utf-8 -*-
from __future__ import unicode_literals

from datetime import date

from . import db


SERIES_TABLES = {
    'rates': 'macro_interest_rate',
    'inflation': 'macro_inflation',
    'labor': 'macro_labor_market',
    'activity': 'macro_economic_activity',
    'financial': 'macro_financial_condition',
    'money': 'macro_money_credit',
}


class CycleRepository(object):
    def latest_rows(self, name, limit=24, as_of=None):
        table = SERIES_TABLES[name]
        if as_of:
            return db.fetch_all(
                'SELECT * FROM %s WHERE observation_date <= %%s ORDER BY observation_date DESC LIMIT %%s' % table,
                (as_of, int(limit)),
            )
        return db.fetch_all(
            'SELECT * FROM %s ORDER BY observation_date DESC LIMIT %%s' % table,
            (int(limit),),
        )

    def latest_fed_stance(self, report_date=None):
        return db.fetch_one(
            'SELECT * FROM fed_policy_stance '
            'WHERE meeting_end_date <= %s ORDER BY meeting_end_date DESC LIMIT 1',
            (report_date or date.today(),),
        )

    def upcoming_risks(self, report_date=None, limit=6):
        return db.fetch_all(
            'SELECT event_date,title,event_category,risk_level,risk_score,days_to_event,'
            'expected_asset_impact FROM fed_policy_risk_window '
            'WHERE event_date >= %s ORDER BY event_date,risk_score DESC LIMIT %s',
            (report_date or date.today(), int(limit)),
        )

    def latest_cftc_signals(self, as_of=None):
        cutoff = as_of or date.today()
        return db.fetch_all(
            'SELECT s.* FROM cftc_position_signal s JOIN ('
            ' SELECT asset_code,participant_type,MAX(report_date) report_date '
            ' FROM cftc_position_signal WHERE report_date <= %s GROUP BY asset_code,participant_type'
            ') x ON x.asset_code=s.asset_code AND x.participant_type=s.participant_type '
            'AND x.report_date=s.report_date ORDER BY s.signal_strength DESC',
            (cutoff,),
        )

    def freshness(self, as_of=None):
        union = []
        cutoff = as_of or date.today()
        args = []
        for name, table in SERIES_TABLES.items():
            union.append("SELECT '%s' source_name, MAX(observation_date) data_date FROM %s WHERE observation_date <= %%s" % (name, table))
            args.append(cutoff)
        union.append("SELECT 'cftc', MAX(report_date) FROM cftc_position_signal WHERE report_date <= %s")
        args.append(cutoff)
        union.append("SELECT 'sec', MAX(filed_date) FROM sec_company_fact WHERE filed_date <= %s")
        args.append(cutoff)
        return db.fetch_all(' UNION ALL '.join(union), tuple(args))

    def ai_analysis(self, report_date=None):
        return db.fetch_one(
            'SELECT report_date,ai_macro_analysis,ai_operation_direction,ai_model,ai_generated_at '
            'FROM global_cycle_report WHERE report_date <= %s '
            'AND (ai_macro_analysis IS NOT NULL OR ai_operation_direction IS NOT NULL) '
            'ORDER BY report_date DESC LIMIT 1',
            (report_date or date.today(),),
        )

    def save_ai_analysis(self, report_date, macro_analysis, operation_direction,
                         model=None):
        return db.execute(
            'UPDATE global_cycle_report SET ai_macro_analysis=%s,ai_operation_direction=%s,'
            'ai_model=%s,ai_generated_at=CURRENT_TIMESTAMP(6) WHERE report_date=%s',
            (macro_analysis, operation_direction, model, report_date),
        )

    def previous_report(self, report_date):
        row = db.fetch_one(
            'SELECT report_json FROM global_cycle_report WHERE report_date < %s '
            'ORDER BY report_date DESC LIMIT 1', (report_date,)
        )
        if not row:
            return None
        import json
        value = row.get('report_json')
        return json.loads(value) if isinstance(value, str) else value

    def latest_saved_report(self):
        row = db.fetch_one('SELECT report_json FROM global_cycle_report ORDER BY report_date DESC LIMIT 1')
        if not row:
            return None
        import json
        value = row.get('report_json')
        return json.loads(value) if isinstance(value, str) else value

    def price_series(self, source_symbol, start_date=None, end_date=None, source_code=None):
        clauses = ['source_symbol=%s']
        args = [source_symbol]
        if source_code:
            clauses.append('source_code=%s'); args.append(source_code)
        if start_date:
            clauses.append('price_date >= %s'); args.append(start_date)
        if end_date:
            clauses.append('price_date <= %s'); args.append(end_date)
        return db.fetch_all(
            'SELECT price_date,open_price,high_price,low_price,close_price,adjusted_close FROM market_price_daily WHERE ' +
            ' AND '.join(clauses) + ' ORDER BY price_date', tuple(args)
        )

    def backtest_results(self, as_of=None, horizon_days=63):
        cutoff = as_of or date.today()
        return db.fetch_all(
            'SELECT * FROM global_cycle_backtest_result WHERE as_of_date <= %s '
            'AND horizon_days=%s AND as_of_date=('
            'SELECT MAX(as_of_date) FROM global_cycle_backtest_result WHERE as_of_date <= %s'
            ') ORDER BY regime_code,average_return DESC',
            (cutoff, int(horizon_days), cutoff),
        )

    def save_backtest_results(self, rows):
        if not rows:
            return
        sql = ('INSERT INTO global_cycle_backtest_result '
               '(as_of_date,regime_code,asset_code,horizon_days,sample_count,average_return,'
               'median_return,positive_ratio,best_return,worst_return) VALUES '
               '(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE '
               'sample_count=VALUES(sample_count),average_return=VALUES(average_return),'
               'median_return=VALUES(median_return),positive_ratio=VALUES(positive_ratio),'
               'best_return=VALUES(best_return),worst_return=VALUES(worst_return),generated_at=CURRENT_TIMESTAMP(6)')
        with db.connection() as conn:
            with conn.cursor() as cursor:
                cursor.executemany(sql, rows)

    def save_report(self, report):
        import json
        db.execute(
            'INSERT INTO global_cycle_report '
            '(report_date,regime_code,regime_name,confidence,summary,growth_score,'
            'inflation_score,liquidity_score,policy_score,risk_score,report_json) '
            'VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) '
            'ON DUPLICATE KEY UPDATE regime_code=VALUES(regime_code),'
            'regime_name=VALUES(regime_name),confidence=VALUES(confidence),'
            'summary=VALUES(summary),growth_score=VALUES(growth_score),'
            'inflation_score=VALUES(inflation_score),liquidity_score=VALUES(liquidity_score),'
            'policy_score=VALUES(policy_score),risk_score=VALUES(risk_score),'
            'report_json=VALUES(report_json),generated_at=CURRENT_TIMESTAMP(6)',
            (
                report['report_date'], report['regime']['code'], report['regime']['name'],
                json.dumps(report['confidence'], ensure_ascii=False), report['summary'], report['dimensions']['growth']['score'],
                report['dimensions']['inflation']['score'], report['dimensions']['liquidity']['score'],
                report['dimensions']['policy']['score'], report['dimensions']['risk']['score'],
                json.dumps(report, ensure_ascii=False, default=str),
            ),
        )
