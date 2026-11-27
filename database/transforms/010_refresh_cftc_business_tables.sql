-- Refresh the standardized CFTC positioning, rolling-extreme and signal layers.
-- p_start_date controls rows written, while rolling calculations always retain
-- the preceding five years of persisted positioning history.
USE macro_data;

DROP PROCEDURE IF EXISTS refresh_cftc_business_tables;
DELIMITER $$
CREATE PROCEDURE refresh_cftc_business_tables(IN p_start_date DATE)
BEGIN
    DECLARE v_start_date DATE DEFAULT '1900-01-01';
    SET v_start_date = COALESCE(p_start_date, '1900-01-01');

    DROP TEMPORARY TABLE IF EXISTS tmp_cftc_positioning;
    CREATE TEMPORARY TABLE tmp_cftc_positioning LIKE cftc_positioning;

    INSERT INTO tmp_cftc_positioning (
        report_date, asset_code, participant_type, source_report,
        cftc_contract_market_code, market_and_exchange_name, open_interest,
        long_position, short_position, spreading_position, net_position,
        long_weekly_change, short_weekly_change, spreading_weekly_change,
        net_weekly_change, long_pct_open_interest, short_pct_open_interest,
        spreading_pct_open_interest, net_pct_open_interest,
        trader_count_long, trader_count_short, trader_count_spreading,
        source_crawled_at
    )
    SELECT x.report_date, x.asset_code, x.participant_type, x.source_report,
           x.cftc_contract_market_code, x.market_and_exchange_name,
           COALESCE(x.open_interest, 0), x.long_position, x.short_position,
           x.spreading_position,
           CASE WHEN x.long_position IS NULL OR x.short_position IS NULL THEN NULL
                ELSE x.long_position - x.short_position END,
           x.long_weekly_change, x.short_weekly_change, x.spreading_weekly_change,
           CASE WHEN x.long_weekly_change IS NULL OR x.short_weekly_change IS NULL THEN NULL
                ELSE x.long_weekly_change - x.short_weekly_change END,
           x.long_pct_open_interest, x.short_pct_open_interest,
           x.spreading_pct_open_interest,
           CASE WHEN x.open_interest IS NULL OR x.open_interest = 0
                     OR x.long_position IS NULL OR x.short_position IS NULL THEN NULL
                ELSE 100.0 * (x.long_position - x.short_position) / x.open_interest END,
           x.trader_count_long, x.trader_count_short, x.trader_count_spreading,
           x.source_crawled_at
    FROM (
        SELECT r.report_date, ref.asset_code, p.participant_type,
               'tff' AS source_report, r.cftc_contract_market_code,
               r.market_and_exchange_name, r.open_interest_all AS open_interest,
               CASE p.participant_type
                 WHEN 'dealer' THEN r.dealer_long
                 WHEN 'asset_manager' THEN r.asset_manager_long
                 WHEN 'leveraged_funds' THEN r.leveraged_funds_long
                 WHEN 'other_reportables' THEN r.other_reportables_long
                 WHEN 'nonreportable' THEN r.nonreportable_long END AS long_position,
               CASE p.participant_type
                 WHEN 'dealer' THEN r.dealer_short
                 WHEN 'asset_manager' THEN r.asset_manager_short
                 WHEN 'leveraged_funds' THEN r.leveraged_funds_short
                 WHEN 'other_reportables' THEN r.other_reportables_short
                 WHEN 'nonreportable' THEN r.nonreportable_short END AS short_position,
               CASE p.participant_type
                 WHEN 'dealer' THEN r.dealer_spreading
                 WHEN 'asset_manager' THEN r.asset_manager_spreading
                 WHEN 'leveraged_funds' THEN r.leveraged_funds_spreading
                 WHEN 'other_reportables' THEN r.other_reportables_spreading
                 WHEN 'nonreportable' THEN NULL END AS spreading_position,
               CASE p.participant_type
                 WHEN 'dealer' THEN r.change_dealer_long
                 WHEN 'asset_manager' THEN r.change_asset_manager_long
                 WHEN 'leveraged_funds' THEN r.change_leveraged_funds_long
                 WHEN 'other_reportables' THEN r.change_other_reportables_long
                 WHEN 'nonreportable' THEN r.change_nonreportable_long END AS long_weekly_change,
               CASE p.participant_type
                 WHEN 'dealer' THEN r.change_dealer_short
                 WHEN 'asset_manager' THEN r.change_asset_manager_short
                 WHEN 'leveraged_funds' THEN r.change_leveraged_funds_short
                 WHEN 'other_reportables' THEN r.change_other_reportables_short
                 WHEN 'nonreportable' THEN r.change_nonreportable_short END AS short_weekly_change,
               CASE p.participant_type
                 WHEN 'dealer' THEN r.change_dealer_spreading
                 WHEN 'asset_manager' THEN r.change_asset_manager_spreading
                 WHEN 'leveraged_funds' THEN r.change_leveraged_funds_spreading
                 WHEN 'other_reportables' THEN r.change_other_reportables_spreading
                 WHEN 'nonreportable' THEN NULL END AS spreading_weekly_change,
               CASE p.participant_type
                 WHEN 'dealer' THEN r.pct_open_interest_dealer_long
                 WHEN 'asset_manager' THEN r.pct_open_interest_asset_manager_long
                 WHEN 'leveraged_funds' THEN r.pct_open_interest_leveraged_funds_long
                 WHEN 'other_reportables' THEN r.pct_open_interest_other_reportables_long
                 WHEN 'nonreportable' THEN r.pct_open_interest_nonreportable_long END AS long_pct_open_interest,
               CASE p.participant_type
                 WHEN 'dealer' THEN r.pct_open_interest_dealer_short
                 WHEN 'asset_manager' THEN r.pct_open_interest_asset_manager_short
                 WHEN 'leveraged_funds' THEN r.pct_open_interest_leveraged_funds_short
                 WHEN 'other_reportables' THEN r.pct_open_interest_other_reportables_short
                 WHEN 'nonreportable' THEN r.pct_open_interest_nonreportable_short END AS short_pct_open_interest,
               CASE p.participant_type
                 WHEN 'dealer' THEN r.pct_open_interest_dealer_spreading
                 WHEN 'asset_manager' THEN r.pct_open_interest_asset_manager_spreading
                 WHEN 'leveraged_funds' THEN r.pct_open_interest_leveraged_funds_spreading
                 WHEN 'other_reportables' THEN r.pct_open_interest_other_reportables_spreading
                 WHEN 'nonreportable' THEN NULL END AS spreading_pct_open_interest,
               CASE p.participant_type
                 WHEN 'dealer' THEN r.traders_dealer_long
                 WHEN 'asset_manager' THEN r.traders_asset_manager_long
                 WHEN 'leveraged_funds' THEN r.traders_leveraged_funds_long
                 WHEN 'other_reportables' THEN r.traders_other_reportables_long
                 WHEN 'nonreportable' THEN NULL END AS trader_count_long,
               CASE p.participant_type
                 WHEN 'dealer' THEN r.traders_dealer_short
                 WHEN 'asset_manager' THEN r.traders_asset_manager_short
                 WHEN 'leveraged_funds' THEN r.traders_leveraged_funds_short
                 WHEN 'other_reportables' THEN r.traders_other_reportables_short
                 WHEN 'nonreportable' THEN NULL END AS trader_count_short,
               CASE p.participant_type
                 WHEN 'dealer' THEN r.traders_dealer_spreading
                 WHEN 'asset_manager' THEN r.traders_asset_manager_spreading
                 WHEN 'leveraged_funds' THEN r.traders_leveraged_funds_spreading
                 WHEN 'other_reportables' THEN r.traders_other_reportables_spreading
                 WHEN 'nonreportable' THEN NULL END AS trader_count_spreading,
               r.crawled_at AS source_crawled_at
        FROM cftc_tff_position r
        JOIN cftc_contract_reference ref
          ON ref.source_report = 'tff'
         AND ref.cftc_contract_market_code = r.cftc_contract_market_code
         AND ref.is_enabled = 1
        CROSS JOIN (
            SELECT 'dealer' participant_type UNION ALL SELECT 'asset_manager'
            UNION ALL SELECT 'leveraged_funds' UNION ALL SELECT 'other_reportables'
            UNION ALL SELECT 'nonreportable'
        ) p
        WHERE r.report_date >= v_start_date

        UNION ALL

        SELECT r.report_date, ref.asset_code, p.participant_type,
               'disaggregated', r.cftc_contract_market_code,
               r.market_and_exchange_name, r.open_interest_all,
               CASE p.participant_type
                 WHEN 'producer_merchant' THEN r.producer_merchant_long
                 WHEN 'swap_dealer' THEN r.swap_dealer_long
                 WHEN 'managed_money' THEN r.managed_money_long
                 WHEN 'other_reportables' THEN r.other_reportables_long
                 WHEN 'nonreportable' THEN r.nonreportable_long END,
               CASE p.participant_type
                 WHEN 'producer_merchant' THEN r.producer_merchant_short
                 WHEN 'swap_dealer' THEN r.swap_dealer_short
                 WHEN 'managed_money' THEN r.managed_money_short
                 WHEN 'other_reportables' THEN r.other_reportables_short
                 WHEN 'nonreportable' THEN r.nonreportable_short END,
               CASE p.participant_type
                 WHEN 'producer_merchant' THEN NULL
                 WHEN 'swap_dealer' THEN r.swap_dealer_spreading
                 WHEN 'managed_money' THEN r.managed_money_spreading
                 WHEN 'other_reportables' THEN r.other_reportables_spreading
                 WHEN 'nonreportable' THEN NULL END,
               CASE p.participant_type
                 WHEN 'producer_merchant' THEN r.change_producer_merchant_long
                 WHEN 'swap_dealer' THEN r.change_swap_dealer_long
                 WHEN 'managed_money' THEN r.change_managed_money_long
                 WHEN 'other_reportables' THEN r.change_other_reportables_long
                 WHEN 'nonreportable' THEN r.change_nonreportable_long END,
               CASE p.participant_type
                 WHEN 'producer_merchant' THEN r.change_producer_merchant_short
                 WHEN 'swap_dealer' THEN r.change_swap_dealer_short
                 WHEN 'managed_money' THEN r.change_managed_money_short
                 WHEN 'other_reportables' THEN r.change_other_reportables_short
                 WHEN 'nonreportable' THEN r.change_nonreportable_short END,
               CASE p.participant_type
                 WHEN 'producer_merchant' THEN NULL
                 WHEN 'swap_dealer' THEN r.change_swap_dealer_spreading
                 WHEN 'managed_money' THEN r.change_managed_money_spreading
                 WHEN 'other_reportables' THEN r.change_other_reportables_spreading
                 WHEN 'nonreportable' THEN NULL END,
               CASE p.participant_type
                 WHEN 'producer_merchant' THEN r.pct_open_interest_producer_merchant_long
                 WHEN 'swap_dealer' THEN r.pct_open_interest_swap_dealer_long
                 WHEN 'managed_money' THEN r.pct_open_interest_managed_money_long
                 WHEN 'other_reportables' THEN r.pct_open_interest_other_reportables_long
                 WHEN 'nonreportable' THEN r.pct_open_interest_nonreportable_long END,
               CASE p.participant_type
                 WHEN 'producer_merchant' THEN r.pct_open_interest_producer_merchant_short
                 WHEN 'swap_dealer' THEN r.pct_open_interest_swap_dealer_short
                 WHEN 'managed_money' THEN r.pct_open_interest_managed_money_short
                 WHEN 'other_reportables' THEN r.pct_open_interest_other_reportables_short
                 WHEN 'nonreportable' THEN r.pct_open_interest_nonreportable_short END,
               CASE p.participant_type
                 WHEN 'producer_merchant' THEN NULL
                 WHEN 'swap_dealer' THEN r.pct_open_interest_swap_dealer_spreading
                 WHEN 'managed_money' THEN r.pct_open_interest_managed_money_spreading
                 WHEN 'other_reportables' THEN r.pct_open_interest_other_reportables_spreading
                 WHEN 'nonreportable' THEN NULL END,
               CASE p.participant_type
                 WHEN 'producer_merchant' THEN r.traders_producer_merchant_long
                 WHEN 'swap_dealer' THEN r.traders_swap_dealer_long
                 WHEN 'managed_money' THEN r.traders_managed_money_long
                 WHEN 'other_reportables' THEN r.traders_other_reportables_long
                 WHEN 'nonreportable' THEN NULL END,
               CASE p.participant_type
                 WHEN 'producer_merchant' THEN r.traders_producer_merchant_short
                 WHEN 'swap_dealer' THEN r.traders_swap_dealer_short
                 WHEN 'managed_money' THEN r.traders_managed_money_short
                 WHEN 'other_reportables' THEN r.traders_other_reportables_short
                 WHEN 'nonreportable' THEN NULL END,
               CASE p.participant_type
                 WHEN 'producer_merchant' THEN NULL
                 WHEN 'swap_dealer' THEN r.traders_swap_dealer_spreading
                 WHEN 'managed_money' THEN r.traders_managed_money_spreading
                 WHEN 'other_reportables' THEN r.traders_other_reportables_spreading
                 WHEN 'nonreportable' THEN NULL END,
               r.crawled_at
        FROM cftc_disaggregated_position r
        JOIN cftc_contract_reference ref
          ON ref.source_report = 'disaggregated'
         AND ref.cftc_contract_market_code = r.cftc_contract_market_code
         AND ref.is_enabled = 1
        CROSS JOIN (
            SELECT 'producer_merchant' participant_type UNION ALL SELECT 'swap_dealer'
            UNION ALL SELECT 'managed_money' UNION ALL SELECT 'other_reportables'
            UNION ALL SELECT 'nonreportable'
        ) p
        WHERE r.report_date >= v_start_date
    ) x;

    INSERT INTO cftc_positioning (
        report_date, asset_code, participant_type, source_report,
        cftc_contract_market_code, market_and_exchange_name, open_interest,
        long_position, short_position, spreading_position, net_position,
        long_weekly_change, short_weekly_change, spreading_weekly_change,
        net_weekly_change, long_pct_open_interest, short_pct_open_interest,
        spreading_pct_open_interest, net_pct_open_interest,
        trader_count_long, trader_count_short, trader_count_spreading,
        source_crawled_at
    )
    SELECT report_date, asset_code, participant_type, source_report,
           cftc_contract_market_code, market_and_exchange_name, open_interest,
           long_position, short_position, spreading_position, net_position,
           long_weekly_change, short_weekly_change, spreading_weekly_change,
           net_weekly_change, long_pct_open_interest, short_pct_open_interest,
           spreading_pct_open_interest, net_pct_open_interest,
           trader_count_long, trader_count_short, trader_count_spreading,
           source_crawled_at
    FROM tmp_cftc_positioning
    ON DUPLICATE KEY UPDATE
        source_report = VALUES(source_report),
        cftc_contract_market_code = VALUES(cftc_contract_market_code),
        market_and_exchange_name = VALUES(market_and_exchange_name),
        open_interest = VALUES(open_interest),
        long_position = VALUES(long_position), short_position = VALUES(short_position),
        spreading_position = VALUES(spreading_position), net_position = VALUES(net_position),
        long_weekly_change = VALUES(long_weekly_change), short_weekly_change = VALUES(short_weekly_change),
        spreading_weekly_change = VALUES(spreading_weekly_change), net_weekly_change = VALUES(net_weekly_change),
        long_pct_open_interest = VALUES(long_pct_open_interest), short_pct_open_interest = VALUES(short_pct_open_interest),
        spreading_pct_open_interest = VALUES(spreading_pct_open_interest), net_pct_open_interest = VALUES(net_pct_open_interest),
        trader_count_long = VALUES(trader_count_long), trader_count_short = VALUES(trader_count_short),
        trader_count_spreading = VALUES(trader_count_spreading), source_crawled_at = VALUES(source_crawled_at);

    DROP TEMPORARY TABLE IF EXISTS tmp_cftc_ranked;
    CREATE TEMPORARY TABLE tmp_cftc_ranked AS
    SELECT report_date, asset_code, participant_type, net_position,
           net_pct_open_interest, source_crawled_at,
           ROW_NUMBER() OVER (PARTITION BY asset_code, participant_type ORDER BY report_date) AS seq
    FROM cftc_positioning
    WHERE net_position IS NOT NULL;
    ALTER TABLE tmp_cftc_ranked
      ADD PRIMARY KEY (asset_code, participant_type, seq),
      ADD KEY idx_tmp_cftc_ranked_date (report_date);

    DROP TEMPORARY TABLE IF EXISTS tmp_cftc_ranked_history;
    CREATE TEMPORARY TABLE tmp_cftc_ranked_history LIKE tmp_cftc_ranked;
    INSERT INTO tmp_cftc_ranked_history SELECT * FROM tmp_cftc_ranked;

    DROP TEMPORARY TABLE IF EXISTS tmp_cftc_extreme;
    CREATE TEMPORARY TABLE tmp_cftc_extreme AS
    SELECT c.report_date, c.asset_code, c.participant_type, c.net_position,
           c.net_pct_open_interest, c.source_crawled_at,
           COUNT(h.seq) AS observations_52w,
           100.0 * SUM(h.net_position <= c.net_position) / COUNT(h.seq) AS percentile_52w,
           CASE WHEN STDDEV_SAMP(h.net_position) IS NULL OR STDDEV_SAMP(h.net_position) = 0 THEN NULL
                ELSE (c.net_position - AVG(h.net_position)) / STDDEV_SAMP(h.net_position) END AS zscore_52w,
           COUNT(h.seq) AS placeholder_count
    FROM tmp_cftc_ranked c
    JOIN tmp_cftc_ranked_history h
      ON h.asset_code = c.asset_code AND h.participant_type = c.participant_type
     AND h.seq BETWEEN CASE WHEN c.seq > 51 THEN c.seq - 51 ELSE 1 END AND c.seq
    WHERE c.report_date >= v_start_date
    GROUP BY c.report_date, c.asset_code, c.participant_type, c.net_position,
             c.net_pct_open_interest, c.source_crawled_at;
    ALTER TABLE tmp_cftc_extreme
      CHANGE placeholder_count observations_3y SMALLINT UNSIGNED NOT NULL DEFAULT 0,
      ADD percentile_3y DECIMAL(9,4) NULL,
      ADD zscore_3y DECIMAL(12,6) NULL,
      ADD observations_5y SMALLINT UNSIGNED NOT NULL DEFAULT 0,
      ADD percentile_5y DECIMAL(9,4) NULL,
      ADD zscore_5y DECIMAL(12,6) NULL,
      ADD PRIMARY KEY (report_date, asset_code, participant_type);

    UPDATE tmp_cftc_extreme e
    JOIN (
        SELECT c.report_date, c.asset_code, c.participant_type,
               COUNT(h.seq) observations_3y,
               100.0 * SUM(h.net_position <= c.net_position) / COUNT(h.seq) percentile_3y,
               CASE WHEN STDDEV_SAMP(h.net_position) IS NULL OR STDDEV_SAMP(h.net_position) = 0 THEN NULL
                    ELSE (c.net_position - AVG(h.net_position)) / STDDEV_SAMP(h.net_position) END zscore_3y
        FROM tmp_cftc_ranked c
        JOIN tmp_cftc_ranked_history h
          ON h.asset_code = c.asset_code AND h.participant_type = c.participant_type
         AND h.seq BETWEEN CASE WHEN c.seq > 155 THEN c.seq - 155 ELSE 1 END AND c.seq
        WHERE c.report_date >= v_start_date
        GROUP BY c.report_date, c.asset_code, c.participant_type, c.net_position
    ) a USING (report_date, asset_code, participant_type)
    SET e.observations_3y = a.observations_3y,
        e.percentile_3y = a.percentile_3y,
        e.zscore_3y = a.zscore_3y;

    UPDATE tmp_cftc_extreme e
    JOIN (
        SELECT c.report_date, c.asset_code, c.participant_type,
               COUNT(h.seq) observations_5y,
               100.0 * SUM(h.net_position <= c.net_position) / COUNT(h.seq) percentile_5y,
               CASE WHEN STDDEV_SAMP(h.net_position) IS NULL OR STDDEV_SAMP(h.net_position) = 0 THEN NULL
                    ELSE (c.net_position - AVG(h.net_position)) / STDDEV_SAMP(h.net_position) END zscore_5y
        FROM tmp_cftc_ranked c
        JOIN tmp_cftc_ranked_history h
          ON h.asset_code = c.asset_code AND h.participant_type = c.participant_type
         AND h.seq BETWEEN CASE WHEN c.seq > 259 THEN c.seq - 259 ELSE 1 END AND c.seq
        WHERE c.report_date >= v_start_date
        GROUP BY c.report_date, c.asset_code, c.participant_type, c.net_position
    ) a USING (report_date, asset_code, participant_type)
    SET e.observations_5y = a.observations_5y,
        e.percentile_5y = a.percentile_5y,
        e.zscore_5y = a.zscore_5y;

    INSERT INTO cftc_positioning_extreme (
        report_date, asset_code, participant_type, net_position,
        net_pct_open_interest, observations_52w, percentile_52w, zscore_52w,
        observations_3y, percentile_3y, zscore_3y,
        observations_5y, percentile_5y, zscore_5y, source_crawled_at
    )
    SELECT report_date, asset_code, participant_type, net_position,
           net_pct_open_interest, observations_52w,
           IF(observations_52w >= 26, percentile_52w, NULL),
           IF(observations_52w >= 26, zscore_52w, NULL),
           observations_3y, IF(observations_3y >= 104, percentile_3y, NULL),
           IF(observations_3y >= 104, zscore_3y, NULL),
           observations_5y, IF(observations_5y >= 208, percentile_5y, NULL),
           IF(observations_5y >= 208, zscore_5y, NULL), source_crawled_at
    FROM tmp_cftc_extreme
    ON DUPLICATE KEY UPDATE
        net_position = VALUES(net_position), net_pct_open_interest = VALUES(net_pct_open_interest),
        observations_52w = VALUES(observations_52w), percentile_52w = VALUES(percentile_52w), zscore_52w = VALUES(zscore_52w),
        observations_3y = VALUES(observations_3y), percentile_3y = VALUES(percentile_3y), zscore_3y = VALUES(zscore_3y),
        observations_5y = VALUES(observations_5y), percentile_5y = VALUES(percentile_5y), zscore_5y = VALUES(zscore_5y),
        source_crawled_at = VALUES(source_crawled_at);

    INSERT INTO cftc_position_signal (
        report_date, asset_code, participant_type, net_position,
        net_weekly_change, reference_percentile, reference_zscore,
        crowding_signal, flow_signal, position_signal, signal_strength,
        source_crawled_at
    )
    SELECT s.report_date, s.asset_code, s.participant_type, s.net_position,
           s.net_weekly_change, s.reference_percentile, s.reference_zscore,
           s.crowding_signal, s.flow_signal,
           CASE WHEN s.crowding_signal IN ('crowded_long','crowded_short') THEN s.crowding_signal
                WHEN s.crowding_signal = 'insufficient_history' AND s.flow_signal = 'neutral' THEN 'insufficient_history'
                ELSE s.flow_signal END AS position_signal,
           CASE WHEN s.crowding_signal IN ('crowded_long','crowded_short')
                  THEN LEAST(100.0, ABS(s.reference_percentile - 50.0) * 2.0)
                WHEN s.open_interest > 0 AND s.net_weekly_change IS NOT NULL
                  THEN LEAST(100.0, 1000.0 * ABS(s.net_weekly_change) / s.open_interest)
                ELSE NULL END AS signal_strength,
           s.source_crawled_at
    FROM (
        SELECT q.*,
               CASE WHEN q.reference_percentile IS NULL AND q.reference_zscore IS NULL THEN 'insufficient_history'
                    WHEN q.reference_percentile >= 95 OR q.reference_zscore >= 2 THEN 'crowded_long'
                    WHEN q.reference_percentile <= 5 OR q.reference_zscore <= -2 THEN 'crowded_short'
                    ELSE 'neutral' END AS crowding_signal,
               CASE WHEN q.long_weekly_change >= 0 AND q.short_weekly_change < 0 AND q.net_weekly_change > 0 THEN 'short_covering'
                    WHEN q.long_weekly_change < 0 AND q.short_weekly_change <= 0 AND q.net_weekly_change < 0 THEN 'long_liquidation'
                    WHEN q.long_weekly_change > 0 AND q.net_weekly_change > 0 THEN 'bullish_building'
                    WHEN q.short_weekly_change > 0 AND q.net_weekly_change < 0 THEN 'bearish_building'
                    ELSE 'neutral' END AS flow_signal
        FROM (
            SELECT p.report_date, p.asset_code, p.participant_type,
                   p.net_position, p.net_weekly_change, p.long_weekly_change,
                   p.short_weekly_change, p.open_interest, p.source_crawled_at,
                   CASE WHEN e.observations_5y >= 208 THEN e.percentile_5y
                        WHEN e.observations_3y >= 104 THEN e.percentile_3y
                        WHEN e.observations_52w >= 26 THEN e.percentile_52w END AS reference_percentile,
                   CASE WHEN e.observations_5y >= 208 THEN e.zscore_5y
                        WHEN e.observations_3y >= 104 THEN e.zscore_3y
                        WHEN e.observations_52w >= 26 THEN e.zscore_52w END AS reference_zscore
            FROM cftc_positioning p
            JOIN cftc_positioning_extreme e
              ON e.report_date = p.report_date AND e.asset_code = p.asset_code
             AND e.participant_type = p.participant_type
            WHERE p.report_date >= v_start_date
        ) q
    ) s
    ON DUPLICATE KEY UPDATE
        net_position = VALUES(net_position), net_weekly_change = VALUES(net_weekly_change),
        reference_percentile = VALUES(reference_percentile), reference_zscore = VALUES(reference_zscore),
        crowding_signal = VALUES(crowding_signal), flow_signal = VALUES(flow_signal),
        position_signal = VALUES(position_signal), signal_strength = VALUES(signal_strength),
        source_crawled_at = VALUES(source_crawled_at);

    DROP TEMPORARY TABLE IF EXISTS tmp_cftc_extreme;
    DROP TEMPORARY TABLE IF EXISTS tmp_cftc_ranked_history;
    DROP TEMPORARY TABLE IF EXISTS tmp_cftc_ranked;
    DROP TEMPORARY TABLE IF EXISTS tmp_cftc_positioning;
END$$
DELIMITER ;
