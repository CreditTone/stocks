USE macro_data;
DROP PROCEDURE IF EXISTS refresh_macro_economic_activity;
DELIMITER $$
CREATE PROCEDURE refresh_macro_economic_activity(IN p_start_date DATE)
BEGIN
 SET p_start_date=COALESCE(p_start_date,'1900-01-01');
 INSERT INTO macro_economic_activity (observation_date,industrial_production_index,industrial_production_mom_pct,industrial_production_yoy_pct,capacity_utilization,capacity_utilization_mom_change,capacity_utilization_yoy_change,source_max_retrieved_at)
 SELECT p.observation_date,p.indpro,100*(p.indpro/m1.indpro-1),100*(p.indpro/y1.indpro-1),p.tcu,p.tcu-m1.tcu,p.tcu-y1.tcu,p.source_max_retrieved_at
 FROM (SELECT observation_date,MAX(CASE WHEN series_id='INDPRO' THEN value END) indpro,MAX(CASE WHEN series_id='TCU' THEN value END) tcu,MAX(retrieved_at) source_max_retrieved_at FROM economic_observation_current WHERE series_id IN ('INDPRO','TCU') AND is_missing=0 GROUP BY observation_date) p
 LEFT JOIN (SELECT observation_date,MAX(CASE WHEN series_id='INDPRO' THEN value END) indpro,MAX(CASE WHEN series_id='TCU' THEN value END) tcu FROM economic_observation_current WHERE series_id IN ('INDPRO','TCU') AND is_missing=0 GROUP BY observation_date) m1 ON m1.observation_date=DATE_SUB(p.observation_date,INTERVAL 1 MONTH)
 LEFT JOIN (SELECT observation_date,MAX(CASE WHEN series_id='INDPRO' THEN value END) indpro,MAX(CASE WHEN series_id='TCU' THEN value END) tcu FROM economic_observation_current WHERE series_id IN ('INDPRO','TCU') AND is_missing=0 GROUP BY observation_date) y1 ON y1.observation_date=DATE_SUB(p.observation_date,INTERVAL 12 MONTH)
 WHERE p.observation_date>=p_start_date
 ON DUPLICATE KEY UPDATE industrial_production_index=VALUES(industrial_production_index),industrial_production_mom_pct=VALUES(industrial_production_mom_pct),industrial_production_yoy_pct=VALUES(industrial_production_yoy_pct),capacity_utilization=VALUES(capacity_utilization),capacity_utilization_mom_change=VALUES(capacity_utilization_mom_change),capacity_utilization_yoy_change=VALUES(capacity_utilization_yoy_change),source_max_retrieved_at=VALUES(source_max_retrieved_at);
END$$
DELIMITER ;
CALL refresh_macro_economic_activity('1900-01-01');
