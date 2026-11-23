USE macro_data;
DROP PROCEDURE IF EXISTS refresh_macro_interest_rate;
DELIMITER $$
CREATE PROCEDURE refresh_macro_interest_rate(IN p_start_date DATE)
BEGIN
    SET p_start_date = COALESCE(p_start_date, '1900-01-01');
    INSERT INTO macro_interest_rate (
        observation_date, fed_funds_effective_rate, fed_funds_monthly_rate,
        treasury_2y, treasury_5y, treasury_10y, treasury_30y,
        spread_2s10s, spread_3m10y, real_rate_5y, real_rate_10y, real_rate_30y,
        breakeven_inflation_5y, breakeven_inflation_10y,
        forward_inflation_5y5y, is_2s10s_inverted, is_3m10y_inverted,
        source_max_retrieved_at
    )
    SELECT observation_date,
        MAX(CASE WHEN series_id='DFF' THEN value END),
        MAX(CASE WHEN series_id='FEDFUNDS' THEN value END),
        MAX(CASE WHEN series_id='DGS2' THEN value END),
        MAX(CASE WHEN series_id='DGS5' THEN value END),
        MAX(CASE WHEN series_id='DGS10' THEN value END),
        MAX(CASE WHEN series_id='DGS30' THEN value END),
        MAX(CASE WHEN series_id='T10Y2Y' THEN value END),
        MAX(CASE WHEN series_id='T10Y3M' THEN value END),
        MAX(CASE WHEN series_id='DFII5' THEN value END),
        MAX(CASE WHEN series_id='DFII10' THEN value END),
        MAX(CASE WHEN series_id='DFII30' THEN value END),
        MAX(CASE WHEN series_id='T5YIE' THEN value END),
        MAX(CASE WHEN series_id='T10YIE' THEN value END),
        MAX(CASE WHEN series_id='T5YIFR' THEN value END),
        CASE WHEN MAX(CASE WHEN series_id='T10Y2Y' THEN value END) IS NULL THEN NULL
             ELSE MAX(CASE WHEN series_id='T10Y2Y' THEN value END) < 0 END,
        CASE WHEN MAX(CASE WHEN series_id='T10Y3M' THEN value END) IS NULL THEN NULL
             ELSE MAX(CASE WHEN series_id='T10Y3M' THEN value END) < 0 END,
        MAX(retrieved_at)
    FROM economic_observation_current
    WHERE series_id IN ('DFF','FEDFUNDS','DGS2','DGS5','DGS10','DGS30',
        'T10Y2Y','T10Y3M','DFII5','DFII10','DFII30','T5YIE','T10YIE','T5YIFR')
      AND observation_date >= p_start_date
    GROUP BY observation_date
    ON DUPLICATE KEY UPDATE
        fed_funds_effective_rate=VALUES(fed_funds_effective_rate), fed_funds_monthly_rate=VALUES(fed_funds_monthly_rate),
        treasury_2y=VALUES(treasury_2y), treasury_5y=VALUES(treasury_5y), treasury_10y=VALUES(treasury_10y), treasury_30y=VALUES(treasury_30y),
        spread_2s10s=VALUES(spread_2s10s), spread_3m10y=VALUES(spread_3m10y),
        real_rate_5y=VALUES(real_rate_5y), real_rate_10y=VALUES(real_rate_10y), real_rate_30y=VALUES(real_rate_30y),
        breakeven_inflation_5y=VALUES(breakeven_inflation_5y), breakeven_inflation_10y=VALUES(breakeven_inflation_10y),
        forward_inflation_5y5y=VALUES(forward_inflation_5y5y), is_2s10s_inverted=VALUES(is_2s10s_inverted),
        is_3m10y_inverted=VALUES(is_3m10y_inverted), source_max_retrieved_at=VALUES(source_max_retrieved_at);
END$$
DELIMITER ;
CALL refresh_macro_interest_rate('1900-01-01');
