# -*- coding: utf-8 -*-
from __future__ import unicode_literals

import os
from datetime import date

from flask import Flask, jsonify, render_template, request

from .backtest import CycleBacktester
from .business_refresh import BusinessTableRefresher
from .change_explainer import explain_changes
from .engine import GlobalCycleEngine, json_safe
from .price_confirmation import PriceConfirmationService
from .paper_trading import PaperTradingService
from .repository import CycleRepository


def create_app():
    app = Flask(__name__)
    repository = CycleRepository()
    engine = GlobalCycleEngine(repository)
    price_confirmation = PriceConfirmationService(repository)
    backtester = CycleBacktester(repository)
    paper_trader = PaperTradingService(repository, price_confirmation)

    def build_report(report_date):
        report = engine.build(report_date)
        report['changes'] = explain_changes(report, repository.previous_report(report['report_date']))
        report['ai_analysis'] = repository.ai_analysis(report['report_date'])
        return report

    @app.route('/')
    def index():
        return render_template('index.html')

    @app.route('/api/report/current')
    def current_report():
        report = build_report(date.today())
        if request.args.get('persist') == '1':
            repository.save_report(report)
        return jsonify(report)

    @app.route('/api/report/refresh', methods=['POST'])
    def refresh_report():
        try:
            business_refresh = BusinessTableRefresher().refresh()
            report = build_report(date.today())
            report['business_refresh'] = business_refresh
            repository.save_report(report)
            return jsonify(report)
        except Exception as exc:
            app.logger.exception('Business-table refresh or report generation failed')
            return jsonify({
                'status': 'error',
                'message': '业务数据清洗或报告生成失败',
                'detail': str(exc),
            }), 500

    @app.route('/api/price-confirmation')
    def current_price_confirmation():
        interval = request.args.get('interval', '1day')
        outputsize = min(5000, max(40, request.args.get('outputsize', 120, type=int)))
        report = engine.build(date.today())
        return jsonify(price_confirmation.build(interval=interval, outputsize=outputsize, report=report))

    @app.route('/api/backtest')
    def current_backtest():
        horizon = request.args.get('horizon', 63, type=int)
        if horizon not in (21, 63, 126, 252):
            return jsonify({'status': 'error', 'message': 'horizon必须为21、63、126或252'}), 400
        return jsonify(json_safe({
            'horizon_days': horizon,
            'results': repository.backtest_results(horizon_days=horizon),
            'warning': '回测使用当前修订后的宏观历史序列，可能存在数据修订偏差。',
        }))

    @app.route('/api/backtest/run', methods=['POST'])
    def run_backtest():
        payload = request.get_json(silent=True) or {}
        start_year = int(payload.get('start_year', request.args.get('start_year', 2007)))
        if start_year < 1990 or start_year > date.today().year:
            return jsonify({'status': 'error', 'message': 'start_year超出允许范围'}), 400
        return jsonify(backtester.run(start_year=start_year))

    @app.route('/api/paper-trading')
    def paper_trading_dashboard():
        return jsonify(json_safe(paper_trader.dashboard()))

    @app.route('/api/paper-trading/orders', methods=['POST'])
    def paper_trading_orders():
        report = engine.build(date.today())
        return jsonify(json_safe(paper_trader.place_daily_orders(report)))

    @app.route('/api/paper-trading/poll', methods=['POST'])
    def paper_trading_poll():
        return jsonify(json_safe(paper_trader.poll_once()))

    @app.route('/api/health')
    def health():
        try:
            freshness = repository.freshness()
            return jsonify(json_safe({'status': 'ok', 'database': 'connected', 'sources': freshness}))
        except Exception as exc:
            return jsonify({'status': 'error', 'message': str(exc)}), 503

    return app


app = create_app()

if __name__ == '__main__':
    app.run(
        host=os.getenv('CYCLE_REPORT_HOST', '127.0.0.1'),
        port=int(os.getenv('CYCLE_REPORT_PORT', '8088')),
        debug=os.getenv('CYCLE_REPORT_DEBUG', '0') == '1',
    )
