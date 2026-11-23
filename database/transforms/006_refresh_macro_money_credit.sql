USE macro_data;
DROP PROCEDURE IF EXISTS refresh_macro_money_credit;
DELIMITER $$
CREATE PROCEDURE refresh_macro_money_credit(IN p_start_date DATE)
BEGIN
 SET p_start_date=COALESCE(p_start_date,'1900-01-01');
 INSERT INTO macro_money_credit (observation_date,m2,m2_mom_pct,m2_yoy_pct,bank_credit,bank_credit_wow_pct,bank_credit_yoy_pct,source_max_retrieved_at)
 SELECT p.observation_date,p.m2,100*(p.m2/m1.m2-1),100*(p.m2/y1m.m2-1),p.credit,100*(p.credit/w1.credit-1),100*(p.credit/y1w.credit-1),p.source_max_retrieved_at
 FROM (SELECT observation_date,MAX(CASE WHEN series_id='M2SL' THEN value END) m2,MAX(CASE WHEN series_id='TOTBKCR' THEN value END) credit,MAX(retrieved_at) source_max_retrieved_at FROM economic_observation_current WHERE series_id IN ('M2SL','TOTBKCR') AND is_missing=0 GROUP BY observation_date) p
 LEFT JOIN (SELECT observation_date,value m2 FROM economic_observation_current WHERE series_id='M2SL' AND is_missing=0) m1 ON m1.observation_date=DATE_SUB(p.observation_date,INTERVAL 1 MONTH)
 LEFT JOIN (SELECT observation_date,value credit FROM economic_observation_current WHERE series_id='TOTBKCR' AND is_missing=0) w1 ON w1.observation_date=DATE_SUB(p.observation_date,INTERVAL 7 DAY)
 LEFT JOIN (SELECT observation_date,value m2 FROM economic_observation_current WHERE series_id='M2SL' AND is_missing=0) y1m ON y1m.observation_date=DATE_SUB(p.observation_date,INTERVAL 12 MONTH)
 LEFT JOIN (SELECT observation_date,value credit FROM economic_observation_current WHERE series_id='TOTBKCR' AND is_missing=0) y1w ON y1w.observation_date=DATE_SUB(p.observation_date,INTERVAL 364 DAY)
 WHERE p.observation_date>=p_start_date
 ON DUPLICATE KEY UPDATE m2=VALUES(m2),m2_mom_pct=VALUES(m2_mom_pct),m2_yoy_pct=VALUES(m2_yoy_pct),bank_credit=VALUES(bank_credit),bank_credit_wow_pct=VALUES(bank_credit_wow_pct),bank_credit_yoy_pct=VALUES(bank_credit_yoy_pct),source_max_retrieved_at=VALUES(source_max_retrieved_at);
END$$
DELIMITER ;
CALL refresh_macro_money_credit('1900-01-01');
