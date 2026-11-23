USE macro_data;
DROP PROCEDURE IF EXISTS refresh_fed_cycle_business_tables;
DELIMITER $$
CREATE PROCEDURE refresh_fed_cycle_business_tables(IN p_start_date DATE, IN p_as_of_date DATE)
BEGIN
  SET p_start_date = COALESCE(p_start_date, '1900-01-01');
  SET p_as_of_date = COALESCE(p_as_of_date, CURDATE());

  INSERT INTO fed_policy_stance
  (meeting_id,meeting_end_date,has_sep,effective_rate,previous_effective_rate,rate_change_bps,
   real_rate_10y,spread_2s10s,policy_action,policy_stance,stance_score,confidence,rationale,source_max_crawled_at)
  WITH base AS (
    SELECT m.meeting_id,m.meeting_end_date,m.has_sep,m.crawled_at,
      CASE WHEN m.meeting_end_date<=p_as_of_date THEN (SELECT r.fed_funds_effective_rate FROM macro_interest_rate r WHERE r.observation_date<=m.meeting_end_date AND r.fed_funds_effective_rate IS NOT NULL ORDER BY r.observation_date DESC LIMIT 1) END eff,
      CASE WHEN m.meeting_end_date<=p_as_of_date THEN (SELECT r.real_rate_10y FROM macro_interest_rate r WHERE r.observation_date<=m.meeting_end_date AND r.real_rate_10y IS NOT NULL ORDER BY r.observation_date DESC LIMIT 1) END real10,
      CASE WHEN m.meeting_end_date<=p_as_of_date THEN (SELECT r.spread_2s10s FROM macro_interest_rate r WHERE r.observation_date<=m.meeting_end_date AND r.spread_2s10s IS NOT NULL ORDER BY r.observation_date DESC LIMIT 1) END s210
    FROM fed_fomc_meeting m
  ), x AS (
    SELECT base.*,LAG(eff) OVER(ORDER BY meeting_end_date) prev_eff FROM base
  )
  SELECT meeting_id,meeting_end_date,has_sep,eff,prev_eff,(eff-prev_eff)*100,real10,s210,
    CASE WHEN prev_eff IS NULL OR eff IS NULL THEN 'unknown' WHEN eff-prev_eff>0.001 THEN 'hike' WHEN eff-prev_eff< -0.001 THEN 'cut' ELSE 'hold' END,
    CASE WHEN eff IS NULL THEN 'unknown' WHEN eff-prev_eff>0.001 OR real10>=1.5 THEN 'hawkish' WHEN eff-prev_eff< -0.001 OR real10<0 THEN 'dovish' ELSE 'neutral' END,
    CASE WHEN eff IS NULL THEN NULL ELSE LEAST(100,GREATEST(-100,COALESCE((eff-prev_eff)*200,0)+COALESCE(real10*12,0))) END,
    CASE WHEN prev_eff IS NULL THEN 'low' ELSE 'medium' END,
    CONCAT('利率动作=',CASE WHEN prev_eff IS NULL OR eff IS NULL THEN '未知' WHEN eff>prev_eff THEN '加息' WHEN eff<prev_eff THEN '降息' ELSE '维持' END,
           '; 10年实际利率=',COALESCE(CAST(real10 AS CHAR),'NA'),'; 2s10s=',COALESCE(CAST(s210 AS CHAR),'NA'),'; 未使用声明文本，属于量化代理判断'),
    crawled_at
  FROM x WHERE meeting_end_date>=p_start_date
  ON DUPLICATE KEY UPDATE effective_rate=VALUES(effective_rate),previous_effective_rate=VALUES(previous_effective_rate),rate_change_bps=VALUES(rate_change_bps),real_rate_10y=VALUES(real_rate_10y),spread_2s10s=VALUES(spread_2s10s),policy_action=VALUES(policy_action),policy_stance=VALUES(policy_stance),stance_score=VALUES(stance_score),confidence=VALUES(confidence),rationale=VALUES(rationale),source_max_crawled_at=VALUES(source_max_crawled_at);

  INSERT INTO fed_rate_projection
  (projection_date,target_period,target_year,fed_funds_median,real_gdp_median,unemployment_median,pce_inflation_median,core_pce_median,prior_projection_rate,revision_bps,path_change_bps,path_direction,source_max_crawled_at)
  WITH rows_expanded AS (
    SELECT p.projection_date,p.crawled_at,j.ord,j.row_json,JSON_UNQUOTE(JSON_EXTRACT(j.row_json,'$[0]')) label
    FROM fed_economic_projection p
    JOIN JSON_TABLE(p.summary_table_json,'$.rows[*]' COLUMNS(ord FOR ORDINALITY,row_json JSON PATH '$')) j
    WHERE p.projection_date>=p_start_date
  ), headers AS (
    SELECT projection_date,row_json header FROM rows_expanded WHERE ord=2
  ), metrics AS (
    SELECT r.projection_date,r.crawled_at,h.header,
      MAX(CASE WHEN r.label='Federal funds rate' THEN r.row_json END) rate_row,
      MAX(CASE WHEN r.label='Change in real GDP' THEN r.row_json END) gdp_row,
      MAX(CASE WHEN r.label='Unemployment rate' THEN r.row_json END) unemp_row,
      MAX(CASE WHEN r.label='PCE inflation' THEN r.row_json END) pce_row,
      MAX(CASE WHEN r.label LIKE 'Core PCE inflation%' THEN r.row_json END) core_row
    FROM rows_expanded r JOIN headers h USING(projection_date) GROUP BY r.projection_date,r.crawled_at,h.header
  ), vals AS (
    SELECT m.projection_date,m.crawled_at,k.ord,
      JSON_UNQUOTE(JSON_EXTRACT(m.header,CONCAT('$[',k.ord-1,']'))) target_period,
      CAST(NULLIF(JSON_UNQUOTE(JSON_EXTRACT(m.rate_row,CONCAT('$[',k.ord,']'))),'') AS DECIMAL(12,6)) rate_val,
      CAST(NULLIF(JSON_UNQUOTE(JSON_EXTRACT(m.gdp_row,CONCAT('$[',k.ord,']'))),'') AS DECIMAL(12,6)) gdp_val,
      CAST(NULLIF(JSON_UNQUOTE(JSON_EXTRACT(m.unemp_row,CONCAT('$[',k.ord,']'))),'') AS DECIMAL(12,6)) unemp_val,
      CAST(NULLIF(JSON_UNQUOTE(JSON_EXTRACT(m.pce_row,CONCAT('$[',k.ord,']'))),'') AS DECIMAL(12,6)) pce_val,
      CAST(NULLIF(JSON_UNQUOTE(JSON_EXTRACT(m.core_row,CONCAT('$[',k.ord,']'))),'') AS DECIMAL(12,6)) core_val
    FROM metrics m JOIN JSON_TABLE(m.header,'$[*]' COLUMNS(ord FOR ORDINALITY)) k
    WHERE k.ord>1 AND k.ord<=JSON_LENGTH(m.rate_row)-1
  ), calc AS (
    SELECT v.*,
      LAG(rate_val) OVER(PARTITION BY projection_date ORDER BY ord) path_prev,
      (SELECT v2.rate_val FROM vals v2 WHERE v2.target_period=v.target_period AND v2.projection_date<v.projection_date ORDER BY v2.projection_date DESC LIMIT 1) prior_rate
    FROM vals v WHERE target_period REGEXP '^[0-9]{4}$|Longer run'
  )
  SELECT projection_date,target_period,CASE WHEN target_period REGEXP '^[0-9]{4}$' THEN CAST(target_period AS UNSIGNED) END,
    rate_val,gdp_val,unemp_val,pce_val,core_val,prior_rate,(rate_val-prior_rate)*100,(rate_val-path_prev)*100,
    CASE WHEN path_prev IS NULL OR rate_val IS NULL THEN 'unknown' WHEN rate_val>path_prev+0.001 THEN 'hike' WHEN rate_val<path_prev-0.001 THEN 'cut' ELSE 'flat' END,crawled_at
  FROM calc
  ON DUPLICATE KEY UPDATE fed_funds_median=VALUES(fed_funds_median),real_gdp_median=VALUES(real_gdp_median),unemployment_median=VALUES(unemployment_median),pce_inflation_median=VALUES(pce_inflation_median),core_pce_median=VALUES(core_pce_median),prior_projection_rate=VALUES(prior_projection_rate),revision_bps=VALUES(revision_bps),path_change_bps=VALUES(path_change_bps),path_direction=VALUES(path_direction),source_max_crawled_at=VALUES(source_max_crawled_at);

  INSERT INTO fed_speech_signal
  (speech_id,speech_date,speaker_name,title,hawkish_score,dovish_score,balance_score,stance,policy_relevance,matched_hawkish_terms,matched_dovish_terms,confidence,source_max_crawled_at)
  SELECT speech_id,speech_date,speaker_name,title,
    (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'inflation.*(elevated|high|persistent|upside risk)')*3 + (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'restrictive')*2 + (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'further (tightening|increase)|raise rates|higher for longer')*3 + (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'not (yet )?time to (cut|ease)|premature to (cut|ease)')*3,
    (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'downside risk.*(employment|growth)|labor market.*(cool|weaken|soften)')*3 + (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'cut rates|lower rates|easing|less restrictive')*3 + (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'inflation.*(declin|moderating|progress)')*2,
    ((LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'inflation.*(elevated|high|persistent|upside risk)')*3 + (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'restrictive')*2 + (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'further (tightening|increase)|raise rates|higher for longer')*3 + (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'not (yet )?time to (cut|ease)|premature to (cut|ease)')*3)
    - ((LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'downside risk.*(employment|growth)|labor market.*(cool|weaken|soften)')*3 + (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'cut rates|lower rates|easing|less restrictive')*3 + (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'inflation.*(declin|moderating|progress)')*2),
    CASE WHEN (((LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'inflation.*(elevated|high|persistent|upside risk)')*3 + (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'restrictive')*2 + (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'further (tightening|increase)|raise rates|higher for longer')*3) - ((LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'cut rates|lower rates|easing|less restrictive')*3 + (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'inflation.*(declin|moderating|progress)')*2)) >=3 THEN 'hawkish'
         WHEN (((LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'inflation.*(elevated|high|persistent|upside risk)')*3 + (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'restrictive')*2) - ((LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'cut rates|lower rates|easing|less restrictive')*3 + (LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'inflation.*(declin|moderating|progress)')*2)) <=-3 THEN 'dovish' ELSE 'neutral' END,
    CASE WHEN LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'monetary policy|inflation|federal funds|interest rate|labor market' THEN 'high' WHEN LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'economic outlook|financial conditions|growth' THEN 'medium' ELSE 'low' END,
    CONCAT_WS(',',IF(LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'inflation.*(elevated|high|persistent|upside risk)','inflation risk',NULL),IF(LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'restrictive','restrictive',NULL),IF(LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'higher for longer|raise rates|further tightening','higher/tightening',NULL)),
    CONCAT_WS(',',IF(LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'cut rates|lower rates|easing|less restrictive','easing/cuts',NULL),IF(LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'inflation.*(declin|moderating|progress)','inflation progress',NULL),IF(LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'labor market.*(cool|weaken|soften)','labor cooling',NULL)),
    CASE WHEN LOWER(CONCAT(title,' ',LEFT(content,6000))) REGEXP 'monetary policy|inflation|federal funds|interest rate' THEN 'medium' ELSE 'low' END,crawled_at
  FROM fed_speech WHERE speech_date>=p_start_date
  ON DUPLICATE KEY UPDATE hawkish_score=VALUES(hawkish_score),dovish_score=VALUES(dovish_score),balance_score=VALUES(balance_score),stance=VALUES(stance),policy_relevance=VALUES(policy_relevance),matched_hawkish_terms=VALUES(matched_hawkish_terms),matched_dovish_terms=VALUES(matched_dovish_terms),confidence=VALUES(confidence),source_max_crawled_at=VALUES(source_max_crawled_at);

  INSERT INTO fed_policy_risk_window
  (event_id,event_date,event_time_text,title,event_category,risk_level,risk_score,expected_asset_impact,is_future,days_to_event,source_max_crawled_at)
  SELECT event_id,event_date,event_time_text,title,
    CASE WHEN LOWER(CONCAT(event_type,' ',title)) REGEXP 'fomc|federal open market' THEN 'fomc'
         WHEN LOWER(title) REGEXP 'minutes' THEN 'minutes'
         WHEN LOWER(event_type) REGEXP 'speech|discussion' THEN 'speech'
         WHEN LOWER(CONCAT(event_type,' ',title)) REGEXP 'financial stability' THEN 'financial_stability'
         WHEN LOWER(CONCAT(event_type,' ',title)) REGEXP 'loan officer|bank credit|consumer credit' THEN 'bank_credit'
         WHEN LOWER(CONCAT(event_type,' ',title)) REGEXP 'reserve balances|money stock|commercial paper' THEN 'liquidity'
         WHEN LOWER(CONCAT(event_type,' ',title)) REGEXP 'interest rates|foreign exchange' THEN 'rates_fx'
         WHEN LOWER(event_type) REGEXP 'statistical releases' THEN 'data_release' ELSE 'other' END,
    CASE WHEN LOWER(CONCAT(event_type,' ',title)) REGEXP 'fomc|federal open market|press conference|summary of economic projections' THEN 'high'
         WHEN LOWER(CONCAT(event_type,' ',title)) REGEXP 'minutes|financial stability|loan officer|bank credit' OR LOWER(event_type) REGEXP 'speech|discussion' THEN 'medium' ELSE 'low' END,
    CASE WHEN LOWER(CONCAT(event_type,' ',title)) REGEXP 'fomc|federal open market|press conference|summary of economic projections' THEN 90
         WHEN LOWER(CONCAT(event_type,' ',title)) REGEXP 'minutes|financial stability|loan officer|bank credit' OR LOWER(event_type) REGEXP 'speech|discussion' THEN 60 ELSE 25 END,
    CASE WHEN LOWER(CONCAT(event_type,' ',title)) REGEXP 'fomc|federal open market' THEN '利率、美元、黄金、长久期债券与成长股波动可能放大'
         WHEN LOWER(event_type) REGEXP 'speech|discussion' THEN '讲话可能重定价降息/加息预期，关注短端利率与美元'
         WHEN LOWER(CONCAT(event_type,' ',title)) REGEXP 'loan officer|bank credit' THEN '关注信用收缩、银行股、高收益债和周期股'
         WHEN LOWER(CONCAT(event_type,' ',title)) REGEXP 'financial stability' THEN '关注信用利差、VIX、银行及高杠杆资产' ELSE '常规数据发布，通常影响有限' END,
    event_date>=p_as_of_date,DATEDIFF(event_date,p_as_of_date),crawled_at
  FROM fed_event_calendar WHERE event_date>=DATE_SUB(p_as_of_date,INTERVAL 7 DAY)
  ON DUPLICATE KEY UPDATE event_time_text=VALUES(event_time_text),title=VALUES(title),event_category=VALUES(event_category),risk_level=VALUES(risk_level),risk_score=VALUES(risk_score),expected_asset_impact=VALUES(expected_asset_impact),is_future=VALUES(is_future),days_to_event=VALUES(days_to_event),source_max_crawled_at=VALUES(source_max_crawled_at);
END$$
DELIMITER ;
CALL refresh_fed_cycle_business_tables('2021-01-01', CURDATE());
