USE macro_data;
DROP PROCEDURE IF EXISTS refresh_macro_financial_condition;
DELIMITER $$
CREATE PROCEDURE refresh_macro_financial_condition(IN p_start_date DATE)
BEGIN
 SET p_start_date=COALESCE(p_start_date,'1900-01-01');
 INSERT INTO macro_financial_condition (observation_date,nfci,adjusted_nfci,stlouis_financial_stress,investment_grade_oas,high_yield_oas,high_yield_ig_spread,source_max_retrieved_at)
 SELECT observation_date,MAX(CASE WHEN series_id='NFCI' THEN value END),MAX(CASE WHEN series_id='ANFCI' THEN value END),MAX(CASE WHEN series_id='STLFSI4' THEN value END),MAX(CASE WHEN series_id='BAMLC0A0CM' THEN value END),MAX(CASE WHEN series_id='BAMLH0A0HYM2' THEN value END),MAX(CASE WHEN series_id='BAMLH0A0HYM2' THEN value END)-MAX(CASE WHEN series_id='BAMLC0A0CM' THEN value END),MAX(retrieved_at)
 FROM economic_observation_current WHERE series_id IN ('NFCI','ANFCI','STLFSI4','BAMLC0A0CM','BAMLH0A0HYM2') AND observation_date>=p_start_date GROUP BY observation_date
 ON DUPLICATE KEY UPDATE nfci=VALUES(nfci),adjusted_nfci=VALUES(adjusted_nfci),stlouis_financial_stress=VALUES(stlouis_financial_stress),investment_grade_oas=VALUES(investment_grade_oas),high_yield_oas=VALUES(high_yield_oas),high_yield_ig_spread=VALUES(high_yield_ig_spread),source_max_retrieved_at=VALUES(source_max_retrieved_at);
END$$
DELIMITER ;
CALL refresh_macro_financial_condition('1900-01-01');
