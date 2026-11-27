-- Build standardized SEC metrics and company/industry cycle signals.
-- p_start_date controls rows written. All history is read so YoY and acceleration remain valid.
USE macro_data;
DROP PROCEDURE IF EXISTS refresh_sec_cycle_business_tables;
DELIMITER $$
CREATE PROCEDURE refresh_sec_cycle_business_tables(IN p_start_date DATE)
BEGIN
    DECLARE v_start_date DATE DEFAULT COALESCE(p_start_date, '1900-01-01');

    DROP TEMPORARY TABLE IF EXISTS tmp_sec_canonical;
    CREATE TEMPORARY TABLE tmp_sec_canonical AS
    SELECT * FROM (
      SELECT f.cik, m.metric_code, f.start_date period_start, f.end_date period_end,
             CASE WHEN m.fact_type='instant' THEN 'instant'
                  WHEN DATEDIFF(f.end_date,f.start_date) BETWEEN 300 AND 430 AND f.form IN ('10-K','20-F','40-F') THEN 'annual'
                  WHEN DATEDIFF(f.end_date,f.start_date) BETWEEN 70 AND 120 THEN 'quarter'
                  WHEN DATEDIFF(f.end_date,f.start_date) BETWEEN 121 AND 299 THEN 'ytd'
                  ELSE NULL END period_type,
             f.fiscal_year, f.fiscal_period,
             f.value_decimal * m.sign_multiplier value_decimal,
             f.unit, f.taxonomy, f.tag, f.accession_number, f.filed_date, f.form, f.crawled_at,
             ROW_NUMBER() OVER (
               PARTITION BY f.cik,m.metric_code,f.end_date,
                 CASE WHEN m.fact_type='instant' THEN 'instant'
                      WHEN DATEDIFF(f.end_date,f.start_date) BETWEEN 300 AND 430 AND f.form IN ('10-K','20-F','40-F') THEN 'annual'
                      WHEN DATEDIFF(f.end_date,f.start_date) BETWEEN 70 AND 120 THEN 'quarter'
                      WHEN DATEDIFF(f.end_date,f.start_date) BETWEEN 121 AND 299 THEN 'ytd' ELSE NULL END
               ORDER BY m.priority, f.filed_date DESC, f.accession_number DESC, f.crawled_at DESC
             ) rn
      FROM sec_company_fact f
      JOIN sec_metric_mapping m ON m.taxonomy=f.taxonomy AND m.source_tag=f.tag AND m.is_enabled=1
      WHERE f.value_decimal IS NOT NULL AND f.end_date IS NOT NULL
        -- Daily refresh only needs the affected filing periods plus enough prior
        -- history for two-year comparisons and quarterly derivations.
        AND f.end_date >= DATE_SUB(v_start_date, INTERVAL 450 DAY)
        AND f.unit='USD'
        AND f.form IN ('10-Q','10-K','20-F','40-F','6-K')
        AND ((m.fact_type='instant' AND f.start_date IS NULL)
          OR (m.fact_type='duration' AND f.start_date IS NOT NULL AND DATEDIFF(f.end_date,f.start_date) BETWEEN 70 AND 430))
    ) ranked
    WHERE rn=1 AND period_type IS NOT NULL;
    ALTER TABLE tmp_sec_canonical ADD PRIMARY KEY(cik,metric_code,period_end,period_type),
      ADD KEY idx_tmp_sec_fy(cik,metric_code,fiscal_year,fiscal_period,period_type);

    DROP TEMPORARY TABLE IF EXISTS tmp_sec_canonical_prior;
    CREATE TEMPORARY TABLE tmp_sec_canonical_prior AS SELECT * FROM tmp_sec_canonical;
    ALTER TABLE tmp_sec_canonical_prior ADD PRIMARY KEY(cik,metric_code,period_end,period_type),
      ADD KEY idx_tmp_sec_prior_fy(cik,metric_code,fiscal_year,fiscal_period,period_type);

    INSERT INTO sec_company_financial_metric
    (cik,ticker,company_name,sector_code,industry_code,cycle_group,metric_code,period_start,period_end,period_type,
     fiscal_year,fiscal_period,value_decimal,unit,source_taxonomy,source_tag,source_accession_number,filed_date,form,is_derived,source_max_crawled_at)
    SELECT c.cik,COALESCE(i.ticker,c.cik),COALESCE(i.company_name,MAX(c.cik) OVER()),i.sector_code,i.industry_code,i.cycle_group,
           c.metric_code,c.period_start,c.period_end,c.period_type,c.fiscal_year,c.fiscal_period,c.value_decimal,c.unit,
           c.taxonomy,c.tag,c.accession_number,c.filed_date,c.form,0,c.crawled_at
    FROM tmp_sec_canonical c LEFT JOIN sec_company_industry_reference i ON i.cik=c.cik
    WHERE c.period_end >= v_start_date
    ON DUPLICATE KEY UPDATE ticker=VALUES(ticker),company_name=VALUES(company_name),sector_code=VALUES(sector_code),
      industry_code=VALUES(industry_code),cycle_group=VALUES(cycle_group),period_start=VALUES(period_start),fiscal_year=VALUES(fiscal_year),
      fiscal_period=VALUES(fiscal_period),value_decimal=VALUES(value_decimal),unit=VALUES(unit),source_taxonomy=VALUES(source_taxonomy),
      source_tag=VALUES(source_tag),source_accession_number=VALUES(source_accession_number),filed_date=VALUES(filed_date),form=VALUES(form),
      is_derived=VALUES(is_derived),source_max_crawled_at=VALUES(source_max_crawled_at);

    -- Derive standalone Q2/Q3 from cumulative YTD facts. Native quarter facts always win.
    INSERT INTO sec_company_financial_metric
    (cik,ticker,company_name,sector_code,industry_code,cycle_group,metric_code,period_start,period_end,period_type,
     fiscal_year,fiscal_period,value_decimal,unit,source_taxonomy,source_tag,source_accession_number,filed_date,form,is_derived,source_max_crawled_at)
    SELECT y.cik,COALESCE(i.ticker,y.cik),i.company_name,i.sector_code,i.industry_code,i.cycle_group,y.metric_code,
           DATE_ADD(p.period_end,INTERVAL 1 DAY),y.period_end,'quarter',y.fiscal_year,y.fiscal_period,
           y.value_decimal-p.value_decimal,y.unit,y.taxonomy,y.tag,y.accession_number,y.filed_date,y.form,1,GREATEST(y.crawled_at,p.crawled_at)
    FROM tmp_sec_canonical y
    JOIN tmp_sec_canonical_prior p ON p.cik=y.cik AND p.metric_code=y.metric_code
      AND ((y.fiscal_period='Q2' AND p.period_type='quarter') OR (y.fiscal_period='Q3' AND p.period_type='ytd'))
      AND DATEDIFF(y.period_end,p.period_end) BETWEEN 70 AND 120
    LEFT JOIN sec_company_industry_reference i ON i.cik=y.cik
    WHERE y.period_type='ytd' AND y.fiscal_period IN ('Q2','Q3') AND y.period_end>=v_start_date
      AND (y.metric_code NOT IN ('revenue','capex') OR y.value_decimal>=p.value_decimal)
      AND NOT EXISTS (SELECT 1 FROM sec_company_financial_metric n WHERE n.cik=y.cik AND n.metric_code=y.metric_code AND n.period_end=y.period_end AND n.period_type='quarter' AND n.is_derived=0)
    ON DUPLICATE KEY UPDATE value_decimal=VALUES(value_decimal),period_start=VALUES(period_start),fiscal_year=VALUES(fiscal_year),
      fiscal_period=VALUES(fiscal_period),is_derived=1,source_accession_number=VALUES(source_accession_number),filed_date=VALUES(filed_date),
      source_max_crawled_at=VALUES(source_max_crawled_at);

    -- Derive Q4 as annual minus Q3 YTD when no native Q4 exists.
    INSERT INTO sec_company_financial_metric
    (cik,ticker,company_name,sector_code,industry_code,cycle_group,metric_code,period_start,period_end,period_type,
     fiscal_year,fiscal_period,value_decimal,unit,source_taxonomy,source_tag,source_accession_number,filed_date,form,is_derived,source_max_crawled_at)
    SELECT a.cik,COALESCE(i.ticker,a.cik),i.company_name,i.sector_code,i.industry_code,i.cycle_group,a.metric_code,
           DATE_ADD(q3.period_end,INTERVAL 1 DAY),a.period_end,'quarter',a.fiscal_year,'Q4',a.value_decimal-q3.value_decimal,
           a.unit,a.taxonomy,a.tag,a.accession_number,a.filed_date,a.form,1,GREATEST(a.crawled_at,q3.crawled_at)
    FROM tmp_sec_canonical a
    JOIN tmp_sec_canonical_prior q3 ON q3.cik=a.cik AND q3.metric_code=a.metric_code
      AND q3.period_type='ytd' AND DATEDIFF(a.period_end,q3.period_end) BETWEEN 70 AND 120
    LEFT JOIN sec_company_industry_reference i ON i.cik=a.cik
    WHERE a.period_type='annual' AND a.period_end>=v_start_date
      AND (a.metric_code NOT IN ('revenue','capex') OR a.value_decimal>=q3.value_decimal)
      AND NOT EXISTS (SELECT 1 FROM sec_company_financial_metric n WHERE n.cik=a.cik AND n.metric_code=a.metric_code AND n.period_end=a.period_end AND n.period_type='quarter' AND n.is_derived=0)
    ON DUPLICATE KEY UPDATE value_decimal=VALUES(value_decimal),period_start=VALUES(period_start),fiscal_year=VALUES(fiscal_year),
      fiscal_period='Q4',is_derived=1,source_accession_number=VALUES(source_accession_number),filed_date=VALUES(filed_date),
      source_max_crawled_at=VALUES(source_max_crawled_at);

    DROP TEMPORARY TABLE IF EXISTS tmp_sec_period_base;
    CREATE TEMPORARY TABLE tmp_sec_period_base AS
    SELECT d.cik,d.ticker,d.company_name,d.industry_code,d.period_end,d.period_type,
      MAX(CASE WHEN d.metric_code='revenue' THEN d.value_decimal END) revenue,
      MAX(CASE WHEN d.metric_code='capex' THEN d.value_decimal END) capex,
      MAX(CASE WHEN d.metric_code='operating_cash_flow' THEN d.value_decimal END) operating_cash_flow,
      MAX(CASE WHEN d.metric_code='inventory' THEN d.value_decimal END) inventory,
      MAX(CASE WHEN d.metric_code='inventory_raw_material' THEN d.value_decimal END) inventory_raw_material,
      MAX(CASE WHEN d.metric_code='inventory_wip' THEN d.value_decimal END) inventory_wip,
      MAX(CASE WHEN d.metric_code='inventory_finished_goods' THEN d.value_decimal END) inventory_finished_goods,
      MAX(CASE WHEN d.metric_code='accounts_receivable' THEN d.value_decimal END) accounts_receivable,
      MAX(CASE WHEN d.metric_code='contract_liability' THEN d.value_decimal END) contract_liability,
      MAX(CASE WHEN d.metric_code='remaining_performance_obligation' THEN d.value_decimal END) remaining_performance_obligation,
      MAX(CASE WHEN d.metric_code='ppe_net' THEN d.value_decimal END) ppe_net,
      MAX(d.source_max_crawled_at) source_max_crawled_at
    FROM (
      SELECT f.cik,f.ticker,f.company_name,f.industry_code,f.period_end,f.period_type,f.metric_code,f.value_decimal,f.source_max_crawled_at
      FROM sec_company_financial_metric f WHERE f.period_type IN ('quarter','annual')
      UNION ALL
      SELECT q.cik,q.ticker,q.company_name,q.industry_code,q.period_end,q.period_type,i.metric_code,i.value_decimal,i.source_max_crawled_at
      FROM sec_company_financial_metric q JOIN sec_company_financial_metric i
        ON i.cik=q.cik AND i.period_end=q.period_end AND i.period_type='instant'
      WHERE q.metric_code='revenue' AND q.period_type IN ('quarter','annual')
        AND i.metric_code IN ('inventory','inventory_raw_material','inventory_wip','inventory_finished_goods','accounts_receivable','contract_liability','remaining_performance_obligation','ppe_net')
    ) d
    GROUP BY d.cik,d.ticker,d.company_name,d.industry_code,d.period_end,d.period_type;
    ALTER TABLE tmp_sec_period_base ADD PRIMARY KEY(cik,period_end,period_type);

    DROP TEMPORARY TABLE IF EXISTS tmp_sec_signal_base;
    CREATE TEMPORARY TABLE tmp_sec_signal_base AS
    SELECT b.*,
      CASE WHEN period_type='quarter' THEN LAG(revenue,4) OVER(PARTITION BY cik,period_type ORDER BY period_end) ELSE LAG(revenue,1) OVER(PARTITION BY cik,period_type ORDER BY period_end) END revenue_yago,
      CASE WHEN period_type='quarter' THEN LAG(revenue,8) OVER(PARTITION BY cik,period_type ORDER BY period_end) ELSE LAG(revenue,2) OVER(PARTITION BY cik,period_type ORDER BY period_end) END revenue_2yago,
      CASE WHEN period_type='quarter' THEN LAG(inventory,4) OVER(PARTITION BY cik,period_type ORDER BY period_end) ELSE LAG(inventory,1) OVER(PARTITION BY cik,period_type ORDER BY period_end) END inventory_yago,
      CASE WHEN period_type='quarter' THEN LAG(accounts_receivable,4) OVER(PARTITION BY cik,period_type ORDER BY period_end) ELSE LAG(accounts_receivable,1) OVER(PARTITION BY cik,period_type ORDER BY period_end) END ar_yago,
      CASE WHEN period_type='quarter' THEN LAG(contract_liability,4) OVER(PARTITION BY cik,period_type ORDER BY period_end) ELSE LAG(contract_liability,1) OVER(PARTITION BY cik,period_type ORDER BY period_end) END contract_yago,
      CASE WHEN period_type='quarter' THEN LAG(remaining_performance_obligation,4) OVER(PARTITION BY cik,period_type ORDER BY period_end) ELSE LAG(remaining_performance_obligation,1) OVER(PARTITION BY cik,period_type ORDER BY period_end) END rpo_yago,
      CASE WHEN period_type='quarter' THEN LAG(capex,4) OVER(PARTITION BY cik,period_type ORDER BY period_end) ELSE LAG(capex,1) OVER(PARTITION BY cik,period_type ORDER BY period_end) END capex_yago,
      CASE WHEN period_type='quarter' THEN LAG(capex,8) OVER(PARTITION BY cik,period_type ORDER BY period_end) ELSE LAG(capex,2) OVER(PARTITION BY cik,period_type ORDER BY period_end) END capex_2yago,
      CASE WHEN period_type='quarter' THEN LAG(ppe_net,4) OVER(PARTITION BY cik,period_type ORDER BY period_end) ELSE LAG(ppe_net,1) OVER(PARTITION BY cik,period_type ORDER BY period_end) END ppe_yago
    FROM tmp_sec_period_base b;
    ALTER TABLE tmp_sec_signal_base ADD PRIMARY KEY(cik,period_end,period_type);

    INSERT INTO sec_company_inventory_signal
    (cik,ticker,company_name,industry_code,period_end,period_type,inventory,inventory_raw_material,inventory_wip,inventory_finished_goods,revenue,
     inventory_yoy_pct,revenue_yoy_pct,inventory_minus_revenue_growth_pct,inventory_to_revenue,raw_material_share_pct,wip_share_pct,
     finished_goods_share_pct,inventory_signal,signal_score,source_max_crawled_at)
    SELECT cik,ticker,company_name,industry_code,period_end,period_type,inventory,inventory_raw_material,inventory_wip,inventory_finished_goods,revenue,
      100*(inventory/NULLIF(inventory_yago,0)-1),100*(revenue/NULLIF(revenue_yago,0)-1),100*((inventory/NULLIF(inventory_yago,0))-(revenue/NULLIF(revenue_yago,0))),
      inventory/NULLIF(revenue,0),100*inventory_raw_material/NULLIF(inventory,0),100*inventory_wip/NULLIF(inventory,0),100*inventory_finished_goods/NULLIF(inventory,0),
      CASE WHEN inventory IS NULL OR revenue IS NULL OR inventory_yago IS NULL OR revenue_yago IS NULL THEN 'insufficient_data'
           WHEN inventory_raw_material IS NOT NULL AND inventory_finished_goods IS NOT NULL
             AND inventory_raw_material>inventory_finished_goods AND 100*(inventory/NULLIF(inventory_yago,0)-1)>100*(revenue/NULLIF(revenue_yago,0)-1)+10 THEN 'upstream_stocking'
           WHEN inventory_finished_goods IS NOT NULL AND inventory_finished_goods/NULLIF(inventory,0)>=0.45
             AND 100*(inventory/NULLIF(inventory_yago,0)-1)>100*(revenue/NULLIF(revenue_yago,0)-1)+10 THEN 'finished_goods_build'
           WHEN 100*(inventory/NULLIF(inventory_yago,0)-1)<-5 THEN 'destocking'
           WHEN 100*(revenue/NULLIF(revenue_yago,0)-1)>100*(inventory/NULLIF(inventory_yago,0)-1)+10 THEN 'demand_outpacing_inventory'
           ELSE 'balanced' END,
      100*((revenue/NULLIF(revenue_yago,0))-(inventory/NULLIF(inventory_yago,0))),source_max_crawled_at
    FROM tmp_sec_signal_base WHERE period_end>=v_start_date AND (inventory IS NOT NULL OR inventory_raw_material IS NOT NULL OR inventory_finished_goods IS NOT NULL)
    ON DUPLICATE KEY UPDATE ticker=VALUES(ticker),company_name=VALUES(company_name),industry_code=VALUES(industry_code),inventory=VALUES(inventory),
      inventory_raw_material=VALUES(inventory_raw_material),inventory_wip=VALUES(inventory_wip),inventory_finished_goods=VALUES(inventory_finished_goods),
      revenue=VALUES(revenue),inventory_yoy_pct=VALUES(inventory_yoy_pct),revenue_yoy_pct=VALUES(revenue_yoy_pct),
      inventory_minus_revenue_growth_pct=VALUES(inventory_minus_revenue_growth_pct),inventory_to_revenue=VALUES(inventory_to_revenue),
      raw_material_share_pct=VALUES(raw_material_share_pct),wip_share_pct=VALUES(wip_share_pct),finished_goods_share_pct=VALUES(finished_goods_share_pct),
      inventory_signal=VALUES(inventory_signal),signal_score=VALUES(signal_score),source_max_crawled_at=VALUES(source_max_crawled_at);

    INSERT INTO sec_company_demand_signal
    (cik,ticker,company_name,industry_code,period_end,period_type,revenue,revenue_yoy_pct,revenue_prior_yoy_pct,revenue_acceleration_pct,
     accounts_receivable,accounts_receivable_yoy_pct,contract_liability,contract_liability_yoy_pct,remaining_performance_obligation,rpo_yoy_pct,
     demand_score,demand_signal,source_max_crawled_at)
    SELECT cik,ticker,company_name,industry_code,period_end,period_type,revenue,
      100*(revenue/NULLIF(revenue_yago,0)-1),100*(revenue_yago/NULLIF(revenue_2yago,0)-1),100*((revenue/NULLIF(revenue_yago,0))-(revenue_yago/NULLIF(revenue_2yago,0))),
      accounts_receivable,100*(accounts_receivable/NULLIF(ar_yago,0)-1),contract_liability,100*(contract_liability/NULLIF(contract_yago,0)-1),
      remaining_performance_obligation,100*(remaining_performance_obligation/NULLIF(rpo_yago,0)-1),
      (CASE WHEN revenue_yago IS NULL THEN 0 ELSE 0.55*100*(revenue/NULLIF(revenue_yago,0)-1) END
       +CASE WHEN contract_yago IS NULL THEN 0 ELSE 0.20*100*(contract_liability/NULLIF(contract_yago,0)-1) END
       +CASE WHEN rpo_yago IS NULL THEN 0 ELSE 0.25*100*(remaining_performance_obligation/NULLIF(rpo_yago,0)-1) END),
      CASE WHEN revenue IS NULL OR revenue_yago IS NULL THEN 'insufficient_data'
           WHEN revenue_2yago IS NOT NULL AND 100*(revenue/NULLIF(revenue_yago,0)-1)>=5 AND 100*((revenue/NULLIF(revenue_yago,0))-(revenue_yago/NULLIF(revenue_2yago,0)))>=3 THEN 'accelerating'
           WHEN 100*(revenue/NULLIF(revenue_yago,0)-1)>=5 AND (contract_yago IS NULL OR contract_liability/NULLIF(contract_yago,0)>=0.95) THEN 'expanding'
           WHEN 100*(revenue/NULLIF(revenue_yago,0)-1)<=-5 THEN 'contracting'
           WHEN revenue_2yago IS NOT NULL AND 100*((revenue/NULLIF(revenue_yago,0))-(revenue_yago/NULLIF(revenue_2yago,0)))<=-5 THEN 'slowing'
           WHEN (contract_yago IS NOT NULL AND contract_liability/NULLIF(contract_yago,0)<0.9) OR (rpo_yago IS NOT NULL AND remaining_performance_obligation/NULLIF(rpo_yago,0)<0.9) THEN 'mixed'
           ELSE 'stable' END,source_max_crawled_at
    FROM tmp_sec_signal_base WHERE period_end>=v_start_date AND revenue IS NOT NULL
    ON DUPLICATE KEY UPDATE ticker=VALUES(ticker),company_name=VALUES(company_name),industry_code=VALUES(industry_code),revenue=VALUES(revenue),
      revenue_yoy_pct=VALUES(revenue_yoy_pct),revenue_prior_yoy_pct=VALUES(revenue_prior_yoy_pct),revenue_acceleration_pct=VALUES(revenue_acceleration_pct),
      accounts_receivable=VALUES(accounts_receivable),accounts_receivable_yoy_pct=VALUES(accounts_receivable_yoy_pct),contract_liability=VALUES(contract_liability),
      contract_liability_yoy_pct=VALUES(contract_liability_yoy_pct),remaining_performance_obligation=VALUES(remaining_performance_obligation),
      rpo_yoy_pct=VALUES(rpo_yoy_pct),demand_score=VALUES(demand_score),demand_signal=VALUES(demand_signal),source_max_crawled_at=VALUES(source_max_crawled_at);

    INSERT INTO sec_capex_cycle_signal
    (cik,ticker,company_name,industry_code,ai_infrastructure_flag,cloud_capex_flag,period_end,period_type,revenue,capex,capex_yoy_pct,
     capex_prior_yoy_pct,capex_acceleration_pct,capex_to_revenue_pct,ppe_net,ppe_yoy_pct,operating_cash_flow,free_cash_flow,
     free_cash_flow_margin_pct,capex_cycle_score,capex_cycle_signal,source_max_crawled_at)
    SELECT b.cik,b.ticker,b.company_name,b.industry_code,COALESCE(i.ai_infrastructure_flag,0),COALESCE(i.cloud_capex_flag,0),b.period_end,b.period_type,
      revenue,capex,100*(capex/NULLIF(capex_yago,0)-1),100*(capex_yago/NULLIF(capex_2yago,0)-1),100*((capex/NULLIF(capex_yago,0))-(capex_yago/NULLIF(capex_2yago,0))),
      100*capex/NULLIF(revenue,0),ppe_net,100*(ppe_net/NULLIF(ppe_yago,0)-1),operating_cash_flow,operating_cash_flow-capex,
      100*(operating_cash_flow-capex)/NULLIF(revenue,0),
      COALESCE(0.7*100*(capex/NULLIF(capex_yago,0)-1),0)+COALESCE(0.3*100*(ppe_net/NULLIF(ppe_yago,0)-1),0),
      CASE WHEN capex IS NULL OR capex_yago IS NULL THEN 'insufficient_data'
           WHEN capex_2yago IS NOT NULL AND capex/NULLIF(capex_yago,0)>=1.10 AND (capex/NULLIF(capex_yago,0))>(capex_yago/NULLIF(capex_2yago,0))+0.05 THEN 'capex_acceleration'
           WHEN capex/NULLIF(capex_yago,0)>=1.10 THEN 'capex_expansion'
           WHEN capex/NULLIF(capex_yago,0)<=0.85 THEN 'capex_contraction'
           WHEN capex_2yago IS NOT NULL AND (capex/NULLIF(capex_yago,0))<(capex_yago/NULLIF(capex_2yago,0))-0.05 THEN 'capex_deceleration'
           ELSE 'capex_stable' END,b.source_max_crawled_at
    FROM tmp_sec_signal_base b LEFT JOIN sec_company_industry_reference i ON i.cik=b.cik
    WHERE b.period_end>=v_start_date AND (capex IS NOT NULL OR ppe_net IS NOT NULL)
    ON DUPLICATE KEY UPDATE ticker=VALUES(ticker),company_name=VALUES(company_name),industry_code=VALUES(industry_code),
      ai_infrastructure_flag=VALUES(ai_infrastructure_flag),cloud_capex_flag=VALUES(cloud_capex_flag),revenue=VALUES(revenue),capex=VALUES(capex),
      capex_yoy_pct=VALUES(capex_yoy_pct),capex_prior_yoy_pct=VALUES(capex_prior_yoy_pct),capex_acceleration_pct=VALUES(capex_acceleration_pct),
      capex_to_revenue_pct=VALUES(capex_to_revenue_pct),ppe_net=VALUES(ppe_net),ppe_yoy_pct=VALUES(ppe_yoy_pct),operating_cash_flow=VALUES(operating_cash_flow),
      free_cash_flow=VALUES(free_cash_flow),free_cash_flow_margin_pct=VALUES(free_cash_flow_margin_pct),capex_cycle_score=VALUES(capex_cycle_score),
      capex_cycle_signal=VALUES(capex_cycle_signal),source_max_crawled_at=VALUES(source_max_crawled_at);

    DROP TEMPORARY TABLE IF EXISTS tmp_sec_industry_company;
    CREATE TEMPORARY TABLE tmp_sec_industry_company AS
    SELECT d.industry_code,CASE WHEN d.period_type='quarter' THEN LAST_DAY(DATE_ADD(MAKEDATE(YEAR(d.period_end),1),INTERVAL (QUARTER(d.period_end)*3-1) MONTH)) ELSE STR_TO_DATE(CONCAT(YEAR(d.period_end),'-12-31'),'%Y-%m-%d') END period_end,d.period_type,d.cik,d.revenue_yoy_pct,d.revenue_acceleration_pct,d.demand_signal,
           inv.inventory_yoy_pct,inv.inventory_minus_revenue_growth_pct,inv.inventory_signal,
           cap.capex_yoy_pct,cap.capex_cycle_signal,
           GREATEST(COALESCE(d.source_max_crawled_at,'1900-01-01'),COALESCE(inv.source_max_crawled_at,'1900-01-01'),COALESCE(cap.source_max_crawled_at,'1900-01-01')) source_max_crawled_at
    FROM sec_company_demand_signal d
    LEFT JOIN sec_company_inventory_signal inv USING(cik,period_end,period_type)
    LEFT JOIN sec_capex_cycle_signal cap USING(cik,period_end,period_type)
    WHERE d.industry_code IS NOT NULL;

    DROP TEMPORARY TABLE IF EXISTS tmp_sec_industry_median;
    CREATE TEMPORARY TABLE tmp_sec_industry_median AS
    SELECT industry_code,period_end,period_type,AVG(revenue_yoy_pct) revenue_yoy_median_pct
    FROM (
      SELECT x.*,ROW_NUMBER() OVER(PARTITION BY industry_code,period_end,period_type ORDER BY revenue_yoy_pct) rn,
             COUNT(*) OVER(PARTITION BY industry_code,period_end,period_type) cnt
      FROM tmp_sec_industry_company x WHERE revenue_yoy_pct IS NOT NULL
    ) z WHERE rn IN (FLOOR((cnt+1)/2),FLOOR((cnt+2)/2))
    GROUP BY industry_code,period_end,period_type;

    INSERT INTO sec_industry_cycle_signal
    (industry_code,period_end,period_type,company_count,revenue_yoy_avg_pct,revenue_yoy_median_pct,revenue_acceleration_breadth_pct,
     demand_expansion_breadth_pct,inventory_yoy_avg_pct,inventory_excess_breadth_pct,destocking_breadth_pct,capex_yoy_avg_pct,
     capex_expansion_breadth_pct,industry_cycle_score,industry_cycle_phase,source_max_crawled_at)
    SELECT x.industry_code,x.period_end,x.period_type,COUNT(DISTINCT x.cik),AVG(x.revenue_yoy_pct),m.revenue_yoy_median_pct,
      100*AVG(x.revenue_acceleration_pct>0),100*AVG(x.demand_signal IN ('accelerating','expanding')),
      AVG(x.inventory_yoy_pct),100*AVG(x.inventory_minus_revenue_growth_pct>10),100*AVG(x.inventory_signal='destocking'),
      AVG(x.capex_yoy_pct),100*AVG(x.capex_cycle_signal IN ('capex_acceleration','capex_expansion')),
      0.45*COALESCE(AVG(x.revenue_yoy_pct),0)+0.25*COALESCE(100*AVG(x.revenue_acceleration_pct>0)-50,0)
       +0.20*COALESCE(100*AVG(x.demand_signal IN ('accelerating','expanding'))-50,0)
       +0.10*COALESCE(AVG(x.capex_yoy_pct),0),
      CASE WHEN COUNT(x.revenue_yoy_pct)<2 THEN 'insufficient_data'
           WHEN AVG(x.revenue_yoy_pct)<-5 THEN 'contraction'
           WHEN 100*AVG(x.inventory_signal='destocking')>=50 AND AVG(x.revenue_yoy_pct)<5 THEN 'destocking'
           WHEN AVG(x.revenue_yoy_pct)>=10 AND 100*AVG(x.inventory_minus_revenue_growth_pct>10)>=40 THEN 'overheating'
           WHEN AVG(x.revenue_yoy_pct)>=5 AND 100*AVG(x.revenue_acceleration_pct>0)>=50 THEN 'expansion'
           WHEN AVG(x.revenue_yoy_pct)>=0 AND 100*AVG(x.revenue_acceleration_pct>0)>=50 THEN 'recovery'
           WHEN AVG(x.revenue_yoy_pct)>=0 AND 100*AVG(x.revenue_acceleration_pct>0)<40 THEN 'slowdown'
           ELSE 'mixed' END,MAX(x.source_max_crawled_at)
    FROM tmp_sec_industry_company x
    LEFT JOIN tmp_sec_industry_median m USING(industry_code,period_end,period_type)
    WHERE x.period_end>=v_start_date
    GROUP BY x.industry_code,x.period_end,x.period_type,m.revenue_yoy_median_pct
    ON DUPLICATE KEY UPDATE company_count=VALUES(company_count),revenue_yoy_avg_pct=VALUES(revenue_yoy_avg_pct),
      revenue_yoy_median_pct=VALUES(revenue_yoy_median_pct),revenue_acceleration_breadth_pct=VALUES(revenue_acceleration_breadth_pct),
      demand_expansion_breadth_pct=VALUES(demand_expansion_breadth_pct),inventory_yoy_avg_pct=VALUES(inventory_yoy_avg_pct),
      inventory_excess_breadth_pct=VALUES(inventory_excess_breadth_pct),destocking_breadth_pct=VALUES(destocking_breadth_pct),
      capex_yoy_avg_pct=VALUES(capex_yoy_avg_pct),capex_expansion_breadth_pct=VALUES(capex_expansion_breadth_pct),
      industry_cycle_score=VALUES(industry_cycle_score),industry_cycle_phase=VALUES(industry_cycle_phase),source_max_crawled_at=VALUES(source_max_crawled_at);
END$$
DELIMITER ;
