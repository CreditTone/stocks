USE macro_data;
DROP PROCEDURE IF EXISTS refresh_macro_labor_market;
DELIMITER $$
CREATE PROCEDURE refresh_macro_labor_market(IN p_start_date DATE)
BEGIN
 SET p_start_date=COALESCE(p_start_date,'1900-01-01');
 INSERT INTO macro_labor_market (observation_date,nonfarm_payrolls,nonfarm_payrolls_change,nonfarm_payrolls_yoy_change,unemployment_rate,job_openings,job_openings_mom_change,job_openings_yoy_change,source_max_retrieved_at)
 SELECT p.observation_date,p.payrolls,p.payrolls-m1.payrolls,p.payrolls-y1.payrolls,p.unemployment,p.openings,p.openings-m1.openings,p.openings-y1.openings,p.source_max_retrieved_at
 FROM (SELECT observation_date,MAX(CASE WHEN series_id='PAYEMS' THEN value END) payrolls,MAX(CASE WHEN series_id='UNRATE' THEN value END) unemployment,MAX(CASE WHEN series_id='JTSJOL' THEN value END) openings,MAX(retrieved_at) source_max_retrieved_at FROM economic_observation_current WHERE series_id IN ('PAYEMS','UNRATE','JTSJOL') AND is_missing=0 GROUP BY observation_date) p
 LEFT JOIN (SELECT observation_date,MAX(CASE WHEN series_id='PAYEMS' THEN value END) payrolls,MAX(CASE WHEN series_id='JTSJOL' THEN value END) openings FROM economic_observation_current WHERE series_id IN ('PAYEMS','JTSJOL') AND is_missing=0 GROUP BY observation_date) m1 ON m1.observation_date=DATE_SUB(p.observation_date,INTERVAL 1 MONTH)
 LEFT JOIN (SELECT observation_date,MAX(CASE WHEN series_id='PAYEMS' THEN value END) payrolls,MAX(CASE WHEN series_id='JTSJOL' THEN value END) openings FROM economic_observation_current WHERE series_id IN ('PAYEMS','JTSJOL') AND is_missing=0 GROUP BY observation_date) y1 ON y1.observation_date=DATE_SUB(p.observation_date,INTERVAL 12 MONTH)
 WHERE p.observation_date>=p_start_date
 ON DUPLICATE KEY UPDATE nonfarm_payrolls=VALUES(nonfarm_payrolls),nonfarm_payrolls_change=VALUES(nonfarm_payrolls_change),nonfarm_payrolls_yoy_change=VALUES(nonfarm_payrolls_yoy_change),unemployment_rate=VALUES(unemployment_rate),job_openings=VALUES(job_openings),job_openings_mom_change=VALUES(job_openings_mom_change),job_openings_yoy_change=VALUES(job_openings_yoy_change),source_max_retrieved_at=VALUES(source_max_retrieved_at);
END$$
DELIMITER ;
CALL refresh_macro_labor_market('1900-01-01');
