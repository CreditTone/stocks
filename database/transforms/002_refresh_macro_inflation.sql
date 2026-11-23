USE macro_data;
DROP PROCEDURE IF EXISTS refresh_macro_inflation;
DELIMITER $$
CREATE PROCEDURE refresh_macro_inflation(IN p_start_date DATE)
BEGIN
    SET p_start_date = COALESCE(p_start_date, '1900-01-01');
    INSERT INTO macro_inflation (
      observation_date,cpi_index,cpi_mom_pct,cpi_yoy_pct,core_cpi_index,core_cpi_mom_pct,core_cpi_yoy_pct,
      pce_index,pce_mom_pct,pce_yoy_pct,core_pce_index,core_pce_mom_pct,core_pce_yoy_pct,
      ppi_final_demand_index,ppi_mom_pct,ppi_yoy_pct,source_max_retrieved_at)
    SELECT p.observation_date,p.cpi,
      100*(p.cpi/m1.cpi-1),100*(p.cpi/y1.cpi-1),p.core_cpi,
      100*(p.core_cpi/m1.core_cpi-1),100*(p.core_cpi/y1.core_cpi-1),p.pce,
      100*(p.pce/m1.pce-1),100*(p.pce/y1.pce-1),p.core_pce,
      100*(p.core_pce/m1.core_pce-1),100*(p.core_pce/y1.core_pce-1),p.ppi,
      100*(p.ppi/m1.ppi-1),100*(p.ppi/y1.ppi-1),p.source_max_retrieved_at
    FROM (
      SELECT observation_date,
        MAX(CASE WHEN series_id='CPIAUCSL' THEN value END) cpi,
        MAX(CASE WHEN series_id='CPILFESL' THEN value END) core_cpi,
        MAX(CASE WHEN series_id='PCEPI' THEN value END) pce,
        MAX(CASE WHEN series_id='PCEPILFE' THEN value END) core_pce,
        MAX(CASE WHEN series_id='PPIFIS' THEN value END) ppi,
        MAX(retrieved_at) source_max_retrieved_at
      FROM economic_observation_current
      WHERE series_id IN ('CPIAUCSL','CPILFESL','PCEPI','PCEPILFE','PPIFIS') AND is_missing=0
      GROUP BY observation_date) p
    LEFT JOIN (SELECT observation_date,
        MAX(CASE WHEN series_id='CPIAUCSL' THEN value END) cpi,MAX(CASE WHEN series_id='CPILFESL' THEN value END) core_cpi,
        MAX(CASE WHEN series_id='PCEPI' THEN value END) pce,MAX(CASE WHEN series_id='PCEPILFE' THEN value END) core_pce,
        MAX(CASE WHEN series_id='PPIFIS' THEN value END) ppi
      FROM economic_observation_current WHERE series_id IN ('CPIAUCSL','CPILFESL','PCEPI','PCEPILFE','PPIFIS') AND is_missing=0 GROUP BY observation_date) m1
      ON m1.observation_date=DATE_SUB(p.observation_date,INTERVAL 1 MONTH)
    LEFT JOIN (SELECT observation_date,
        MAX(CASE WHEN series_id='CPIAUCSL' THEN value END) cpi,MAX(CASE WHEN series_id='CPILFESL' THEN value END) core_cpi,
        MAX(CASE WHEN series_id='PCEPI' THEN value END) pce,MAX(CASE WHEN series_id='PCEPILFE' THEN value END) core_pce,
        MAX(CASE WHEN series_id='PPIFIS' THEN value END) ppi
      FROM economic_observation_current WHERE series_id IN ('CPIAUCSL','CPILFESL','PCEPI','PCEPILFE','PPIFIS') AND is_missing=0 GROUP BY observation_date) y1
      ON y1.observation_date=DATE_SUB(p.observation_date,INTERVAL 12 MONTH)
    WHERE p.observation_date >= p_start_date
    ON DUPLICATE KEY UPDATE cpi_index=VALUES(cpi_index),cpi_mom_pct=VALUES(cpi_mom_pct),cpi_yoy_pct=VALUES(cpi_yoy_pct),
      core_cpi_index=VALUES(core_cpi_index),core_cpi_mom_pct=VALUES(core_cpi_mom_pct),core_cpi_yoy_pct=VALUES(core_cpi_yoy_pct),
      pce_index=VALUES(pce_index),pce_mom_pct=VALUES(pce_mom_pct),pce_yoy_pct=VALUES(pce_yoy_pct),
      core_pce_index=VALUES(core_pce_index),core_pce_mom_pct=VALUES(core_pce_mom_pct),core_pce_yoy_pct=VALUES(core_pce_yoy_pct),
      ppi_final_demand_index=VALUES(ppi_final_demand_index),ppi_mom_pct=VALUES(ppi_mom_pct),ppi_yoy_pct=VALUES(ppi_yoy_pct),source_max_retrieved_at=VALUES(source_max_retrieved_at);
END$$
DELIMITER ;
CALL refresh_macro_inflation('1900-01-01');
