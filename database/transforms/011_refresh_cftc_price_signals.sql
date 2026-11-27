USE macro_data;
DROP PROCEDURE IF EXISTS refresh_cftc_price_signals;
DELIMITER $$
CREATE PROCEDURE refresh_cftc_price_signals(IN p_start_date DATE)
BEGIN
  DECLARE v_start DATE DEFAULT '1900-01-01'; SET v_start=COALESCE(p_start_date,'1900-01-01');
  DROP TEMPORARY TABLE IF EXISTS tmp_cftc_feature0;
  CREATE TEMPORARY TABLE tmp_cftc_feature0 AS
  SELECT p.report_date,p.asset_code,p.participant_type,p.net_position,p.source_crawled_at,
    p.net_position-LAG(p.net_position,4) OVER w net_change_4w,
    p.net_position-LAG(p.net_position,13) OVER w net_change_13w,
    p.net_position-LAG(p.net_position,26) OVER w net_change_26w,
    e.percentile_5y-LAG(e.percentile_5y,4) OVER w percentile_change_4w,
    e.zscore_5y-LAG(e.zscore_5y,4) OVER w zscore_change_4w,
    s.crowding_signal,LAG(s.crowding_signal) OVER w previous_crowding
  FROM cftc_positioning p JOIN cftc_positioning_extreme e USING(report_date,asset_code,participant_type)
  JOIN cftc_position_signal s USING(report_date,asset_code,participant_type)
  WINDOW w AS (PARTITION BY p.asset_code,p.participant_type ORDER BY p.report_date);
  ALTER TABLE tmp_cftc_feature0 ADD KEY idx_f0(asset_code,participant_type,report_date);

  DROP TEMPORARY TABLE IF EXISTS tmp_cftc_feature1;
  CREATE TEMPORARY TABLE tmp_cftc_feature1 AS
  SELECT x.*,SUM(CASE WHEN crowding_signal<>previous_crowding OR previous_crowding IS NULL THEN 1 ELSE 0 END)
    OVER(PARTITION BY asset_code,participant_type ORDER BY report_date) crowd_group
  FROM tmp_cftc_feature0 x;
  ALTER TABLE tmp_cftc_feature1 ADD KEY idx_f1(asset_code,participant_type,report_date);

  INSERT INTO cftc_positioning_trend(report_date,asset_code,participant_type,net_position,net_change_4w,net_change_13w,net_change_26w,
    percentile_change_4w,zscore_change_4w,position_momentum,weeks_in_extreme,extreme_transition,source_crawled_at)
  SELECT * FROM (SELECT report_date,asset_code,participant_type,net_position,net_change_4w,net_change_13w,net_change_26w,
    percentile_change_4w,zscore_change_4w,
    CASE WHEN net_change_13w IS NULL THEN 'insufficient_history'
      WHEN net_change_4w>0 AND net_change_13w>0 AND net_change_4w*3>net_change_13w THEN 'accelerating_long'
      WHEN net_change_4w>=0 AND net_change_13w>0 THEN 'decelerating_long'
      WHEN net_change_4w<0 AND net_change_13w<0 AND net_change_4w*3<net_change_13w THEN 'accelerating_short'
      WHEN net_change_4w<=0 AND net_change_13w<0 THEN 'decelerating_short' ELSE 'neutral' END position_momentum,
    CASE WHEN crowding_signal IN('crowded_long','crowded_short') THEN ROW_NUMBER() OVER(PARTITION BY asset_code,participant_type,crowd_group ORDER BY report_date) ELSE 0 END weeks_in_extreme,
    CASE WHEN crowding_signal='insufficient_history' THEN 'insufficient_history'
      WHEN crowding_signal='crowded_long' AND previous_crowding<>'crowded_long' THEN 'entered_crowded_long'
      WHEN crowding_signal='crowded_short' AND previous_crowding<>'crowded_short' THEN 'entered_crowded_short'
      WHEN previous_crowding='crowded_long' AND crowding_signal<>'crowded_long' THEN 'exited_crowded_long'
      WHEN previous_crowding='crowded_short' AND crowding_signal<>'crowded_short' THEN 'exited_crowded_short'
      WHEN crowding_signal='crowded_long' THEN 'persisted_crowded_long'
      WHEN crowding_signal='crowded_short' THEN 'persisted_crowded_short' ELSE 'none' END extreme_transition,source_crawled_at
    FROM tmp_cftc_feature1) z WHERE report_date>=v_start
  ON DUPLICATE KEY UPDATE net_position=VALUES(net_position),net_change_4w=VALUES(net_change_4w),net_change_13w=VALUES(net_change_13w),
    net_change_26w=VALUES(net_change_26w),percentile_change_4w=VALUES(percentile_change_4w),zscore_change_4w=VALUES(zscore_change_4w),
    position_momentum=VALUES(position_momentum),weeks_in_extreme=VALUES(weeks_in_extreme),extreme_transition=VALUES(extreme_transition),source_crawled_at=VALUES(source_crawled_at);

  DROP TEMPORARY TABLE IF EXISTS tmp_cftc_weekly_price;
  CREATE TEMPORARY TABLE tmp_cftc_weekly_price AS
  SELECT d.report_date,d.asset_code,r.return_direction,p.price_date,p.close_price,p.crawled_at
  FROM (SELECT DISTINCT report_date,asset_code FROM cftc_positioning
        WHERE report_date >= DATE_SUB(v_start, INTERVAL 13 WEEK)) d
  JOIN market_price_reference r ON r.asset_code=d.asset_code AND r.is_enabled=1
  LEFT JOIN market_price_daily p ON p.source_code=r.source_code AND p.source_symbol=r.source_symbol
    AND p.price_date=(SELECT MAX(p2.price_date) FROM market_price_daily p2 WHERE p2.source_code=r.source_code AND p2.source_symbol=r.source_symbol
      AND p2.price_date<=d.report_date AND p2.price_date>=DATE_SUB(d.report_date,INTERVAL 7 DAY));
  ALTER TABLE tmp_cftc_weekly_price ADD PRIMARY KEY(asset_code,report_date);

  DROP TEMPORARY TABLE IF EXISTS tmp_cftc_weekly_return;
  CREATE TEMPORARY TABLE tmp_cftc_weekly_return AS
  SELECT report_date,asset_code,price_date,close_price,crawled_at,
    return_direction*(close_price/LAG(close_price,1) OVER w-1) r1,
    return_direction*(close_price/LAG(close_price,4) OVER w-1) r4,
    return_direction*(close_price/LAG(close_price,12) OVER w-1) r12
  FROM tmp_cftc_weekly_price WINDOW w AS(PARTITION BY asset_code ORDER BY report_date);
  ALTER TABLE tmp_cftc_weekly_return ADD PRIMARY KEY(asset_code,report_date);

  INSERT INTO cftc_price_position_signal(report_date,asset_code,participant_type,price_date,close_price,price_return_1w,price_return_4w,price_return_12w,
    net_position,net_change_4w,net_change_13w,position_percentile,price_position_regime,divergence_signal,composite_score,source_crawled_at)
  SELECT q.report_date,q.asset_code,q.participant_type,q.price_date,q.close_price,q.r1,q.r4,q.r12,q.net_position,q.net_change_4w,q.net_change_13w,q.position_percentile,
    CASE WHEN q.r4 IS NULL OR q.net_change_4w IS NULL THEN 'insufficient_data'
      WHEN q.r4>0 AND q.net_change_4w>0 THEN 'bullish_confirmation'
      WHEN q.r4<0 AND q.net_change_4w<0 THEN 'bearish_confirmation'
      WHEN q.r4<0 AND q.net_change_4w>0 THEN 'bullish_divergence'
      WHEN q.r4>0 AND q.net_change_4w<0 THEN 'bearish_divergence'
      WHEN q.flow_signal='short_covering' AND q.r1>0 THEN 'short_covering_rally'
      WHEN q.flow_signal='long_liquidation' AND q.r1<0 THEN 'long_liquidation_decline' ELSE 'mixed' END,
    CASE WHEN q.r4<0 AND q.net_change_4w>0 THEN 'bullish_divergence' WHEN q.r4>0 AND q.net_change_4w<0 THEN 'bearish_divergence'
      WHEN q.r4 IS NULL OR q.net_change_4w IS NULL THEN 'insufficient_data' ELSE 'none' END,
    CASE WHEN q.r4 IS NULL OR q.net_change_4w IS NULL THEN NULL ELSE LEAST(100,ABS(q.r4)*500+LEAST(50,ABS(q.net_change_4w)/GREATEST(q.open_interest,1)*500)) END,
    GREATEST(q.position_crawled_at,q.price_crawled_at)
  FROM (SELECT p.report_date,p.asset_code,p.participant_type,w.price_date,w.close_price,w.r1,w.r4,w.r12,p.net_position,t.net_change_4w,t.net_change_13w,
      COALESCE(e.percentile_5y,e.percentile_3y,e.percentile_52w) position_percentile,s.flow_signal,p.open_interest,
      p.source_crawled_at position_crawled_at,w.crawled_at price_crawled_at
    FROM cftc_positioning p JOIN cftc_positioning_trend t USING(report_date,asset_code,participant_type)
    JOIN cftc_positioning_extreme e USING(report_date,asset_code,participant_type) JOIN cftc_position_signal s USING(report_date,asset_code,participant_type)
    LEFT JOIN tmp_cftc_weekly_return w USING(report_date,asset_code) WHERE p.report_date>=v_start) q
  ON DUPLICATE KEY UPDATE price_date=VALUES(price_date),close_price=VALUES(close_price),price_return_1w=VALUES(price_return_1w),price_return_4w=VALUES(price_return_4w),
    price_return_12w=VALUES(price_return_12w),net_position=VALUES(net_position),net_change_4w=VALUES(net_change_4w),net_change_13w=VALUES(net_change_13w),
    position_percentile=VALUES(position_percentile),price_position_regime=VALUES(price_position_regime),divergence_signal=VALUES(divergence_signal),
    composite_score=VALUES(composite_score),source_crawled_at=VALUES(source_crawled_at);
END$$
DELIMITER ;
