# -*- coding: utf-8 -*-
from __future__ import unicode_literals

from collections import OrderedDict

import scrapy

from stocks_crawler.common.cftc import (
    bulk_rows, bulk_url, bulk_years, date_value, datetime_value, decimal_value,
    first, integer_value, mysql_settings, resolve_date_window, row_hash, utcnow_text,
)


class CftcDisaggregatedPositionSpider(scrapy.Spider):
    """CFTC Disaggregated Commitments of Traders, futures-only report."""

    name = "cftc_disaggregated_position"
    dataset_id = "72hh-3qpy"
    page_size = 5000
    custom_settings = {
        "RETRY_ENABLED": True,
        "RETRY_TIMES": 5,
        "DOWNLOAD_TIMEOUT": 60,
        "RANDOMIZE_DOWNLOAD_DELAY": "True",
        "DOWNLOAD_DELAY": 1,
        "CONCURRENT_REQUESTS": 1,
        "COOKIES_ENABLED": False,
        "USER_AGENT": "macro-data-research/1.0 (CFTC COT collector)",

        "ITEM_PIPELINES": {
            "stocks_crawler.pipelines.MysqlTwistedPipeline": 302,
        },
        **mysql_settings()
    }

    def __init__(self, mode="full", start_date=None, end_date=None,
                 lookback_days=28, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mode, self.start_date, self.end_date = resolve_date_window(
            mode, start_date, end_date, lookback_days,
        )

    def start_requests(self):
        self.logger.info("CFTC disaggregated mode=%s start_date=%s end_date=%s dataset=%s",
                         self.mode, self.start_date, self.end_date, self.dataset_id)
        for year in bulk_years(self.start_date, self.end_date):
            yield scrapy.Request(
                bulk_url("disaggregated", year), callback=self.parse,
                cb_kwargs={"year": year}, dont_filter=True,
                headers={"Accept": "application/zip"},
            )

    def parse(self, response, year):
        rows = list(bulk_rows(response.body, self.start_date, self.end_date))
        now = utcnow_text()
        for row in rows:
            for item in self._items(row, now):
                yield item
        self.logger.info("CFTC disaggregated bulk year=%s rows=%s", year, len(rows))

    def _items(self, row, now):
        report_date = date_value(first(row, "report_date_as_yyyy_mm_dd", "report_date"))
        market_name = first(row, "market_and_exchange_names", "market_and_exchange_name")
        contract_code = first(row, "cftc_contract_market_code")
        if not report_date or not market_name or not contract_code:
            raise ValueError("CFTC disaggregated row misses report date, market name or contract code")
        report_type = first(row, "futonly_or_combined") or "futures_only"
        values = OrderedDict()
        values["position_id"] = row_hash([report_type, report_date, contract_code, market_name])
        values["report_date"] = report_date
        values["report_type"] = report_type
        values["market_and_exchange_name"] = market_name
        values["cftc_contract_market_code"] = contract_code
        values["cftc_market_code"] = first(row, "cftc_market_code")
        values["cftc_region_code"] = first(row, "cftc_region_code")
        values["cftc_commodity_code"] = first(row, "cftc_commodity_code")
        values["contract_units"] = first(row, "contract_units")
        values["open_interest_all"] = integer_value(first(row, "open_interest_all"))
        mappings = [
            ("producer_merchant_long", "prod_merc_positions_long"), ("producer_merchant_short", "prod_merc_positions_short"),
            ("swap_dealer_long", "swap_positions_long_all"), ("swap_dealer_short", "swap__positions_short_all"),
            ("swap_dealer_spreading", "swap__positions_spread_all"),
            ("managed_money_long", "m_money_positions_long_all"), ("managed_money_short", "m_money_positions_short_all"),
            ("managed_money_spreading", "m_money_positions_spread"),
            ("other_reportables_long", "other_rept_positions_long"), ("other_reportables_short", "other_rept_positions_short"),
            ("other_reportables_spreading", "other_rept_positions_spread"),
            ("total_reportables_long", "tot_rept_positions_long_all"), ("total_reportables_short", "tot_rept_positions_short"),
            ("nonreportable_long", "nonrept_positions_long_all"), ("nonreportable_short", "nonrept_positions_short_all"),
        ]
        for target, source in mappings:
            values[target] = integer_value(first(row, source, source + "_all"))
        change_sources = {
            "change_open_interest": "change_in_open_interest_all",
            "change_producer_merchant_long": "change_in_prod_merc_long", "change_producer_merchant_short": "change_in_prod_merc_short",
            "change_swap_dealer_long": "change_in_swap_long_all", "change_swap_dealer_short": "change_in_swap_short_all",
            "change_swap_dealer_spreading": "change_in_swap_spread_all",
            "change_managed_money_long": "change_in_m_money_long_all", "change_managed_money_short": "change_in_m_money_short_all",
            "change_managed_money_spreading": "change_in_m_money_spread",
            "change_other_reportables_long": "change_in_other_rept_long", "change_other_reportables_short": "change_in_other_rept_short",
            "change_other_reportables_spreading": "change_in_other_rept_spread",
            "change_total_reportables_long": "change_in_tot_rept_long_all", "change_total_reportables_short": "change_in_tot_rept_short",
            "change_nonreportable_long": "change_in_nonrept_long_all", "change_nonreportable_short": "change_in_nonrept_short_all",
        }
        for target, source in change_sources.items():
            values[target] = integer_value(first(row, source, source + "_all"))
        pct_sources = {
            "pct_open_interest_producer_merchant_long": "pct_of_oi_prod_merc_long", "pct_open_interest_producer_merchant_short": "pct_of_oi_prod_merc_short",
            "pct_open_interest_swap_dealer_long": "pct_of_oi_swap_long_all", "pct_open_interest_swap_dealer_short": "pct_of_oi_swap_short_all",
            "pct_open_interest_swap_dealer_spreading": "pct_of_oi_swap_spread_all",
            "pct_open_interest_managed_money_long": "pct_of_oi_m_money_long_all", "pct_open_interest_managed_money_short": "pct_of_oi_m_money_short_all",
            "pct_open_interest_managed_money_spreading": "pct_of_oi_m_money_spread",
            "pct_open_interest_other_reportables_long": "pct_of_oi_other_rept_long", "pct_open_interest_other_reportables_short": "pct_of_oi_other_rept_short",
            "pct_open_interest_other_reportables_spreading": "pct_of_oi_other_rept_spread",
            "pct_open_interest_total_reportables_long": "pct_of_oi_tot_rept_long_all", "pct_open_interest_total_reportables_short": "pct_of_oi_tot_rept_short",
            "pct_open_interest_nonreportable_long": "pct_of_oi_nonrept_long_all", "pct_open_interest_nonreportable_short": "pct_of_oi_nonrept_short_all",
        }
        for target, source in pct_sources.items():
            values[target] = decimal_value(first(row, source, source + "_all"))
        trader_sources = {
            "traders_total": "traders_tot_all", "traders_producer_merchant_long": "traders_prod_merc_long",
            "traders_producer_merchant_short": "traders_prod_merc_short", "traders_swap_dealer_long": "traders_swap_long_all",
            "traders_swap_dealer_short": "traders_swap_short_all", "traders_swap_dealer_spreading": "traders_swap_spread_all",
            "traders_managed_money_long": "traders_m_money_long_all", "traders_managed_money_short": "traders_m_money_short_all",
            "traders_managed_money_spreading": "traders_m_money_spread_all", "traders_other_reportables_long": "traders_other_rept_long",
            "traders_other_reportables_short": "traders_other_rept_short", "traders_other_reportables_spreading": "traders_other_rept_spread",
            "traders_total_reportables_long": "traders_tot_rept_long_all", "traders_total_reportables_short": "traders_tot_rept_short_all",
        }
        for target, source in trader_sources.items():
            values[target] = integer_value(first(row, source, source + "_all"))
        values["source_dataset_id"] = self.dataset_id
        values["source_updated_at"] = datetime_value(first(row, ":updated_at", "updated_at"))
        values["crawled_at"] = now
        values["source_report"] = "disaggregated"
        return ({
            "report_date": report_date,
            "contract_code": contract_code,
            "_business": {
                "processor": "cftc_position",
                "payload": dict(values),
            },
        },)
