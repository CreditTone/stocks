-- Broad cycle-oriented industry classification for the configured Nasdaq-100 universe.
-- This is intentionally coarser than GICS and should be maintained when constituents change.
USE macro_data;

INSERT INTO sec_company_industry_reference
(cik,ticker,company_name,sector_code,industry_code,cycle_group,ai_infrastructure_flag,cloud_capex_flag,notes)
SELECT r.cik,
       COALESCE(MAX(CASE WHEN r.ticker IN (
         'AAPL','ABNB','ADBE','ADI','ADP','ADSK','AEP','ALAB','ALNY','AMAT','AMD','AMGN','AMZN','APP','ARM','ASML','AVGO','AXON','BKNG','BKR','CCEP','CDNS','CEG','CMCSA','COST','CPRT','CRWD','CRWV','CSCO','CSX','CTAS','DASH','DDOG','DXCM','EXC','FANG','FAST','FER','FTNT','GEHC','GILD','GOOGL','HON','HONA','IDXX','INTC','INTU','ISRG','KDP','KLAC','LIN','LITE','LRCX','MAR','MCHP','MDLZ','MELI','META','MNST','MPWR','MRNA','MRVL','MSFT','MSTR','MU','NBIS','NFLX','NVDA','NXPI','ODFL','ORLY','PANW','PAYX','PCAR','PDD','PEP','PLTR','PYPL','QCOM','REGN','RKLB','ROP','ROST','SBUX','SHOP','SNDK','SNPS','SPCX','STX','TER','TRI','TMUS','TSLA','TTWO','TXN','VRTX','WDAY','WDC','WMT','XEL'
       ) THEN r.ticker END), MIN(r.ticker)) ticker,
       MAX(r.company_name),
       CASE
         WHEN SUM(r.ticker IN ('NVDA','AMD','INTC','AVGO','QCOM','TXN','ADI','MCHP','MPWR','MRVL','NXPI','ARM','MU')) > 0 THEN 'technology'
         WHEN SUM(r.ticker IN ('ASML','AMAT','LRCX','KLAC','TER','ALAB','LITE')) > 0 THEN 'technology'
         WHEN SUM(r.ticker IN ('MSFT','ORCL','ADBE','ADSK','CDNS','SNPS','INTU','WDAY','PLTR','CRWD','PANW','FTNT','DDOG','APP','SHOP')) > 0 THEN 'technology'
         WHEN SUM(r.ticker IN ('AMZN','GOOG','GOOGL','META','CRWV','NBIS','CSCO','AAPL','STX','WDC','SNDK','MSTR')) > 0 THEN 'technology'
         WHEN SUM(r.ticker IN ('AMGN','ALNY','GILD','MRNA','REGN','VRTX','DXCM','IDXX','ISRG','GEHC')) > 0 THEN 'healthcare'
         WHEN SUM(r.ticker IN ('AEP','CEG','EXC','XEL','BKR','FANG')) > 0 THEN 'energy_utilities'
         WHEN SUM(r.ticker IN ('HON','HONA','AXON','CSX','FER','ODFL','PCAR','RKLB','SPCX','ROP','FAST','CTAS','CPRT')) > 0 THEN 'industrials'
         WHEN SUM(r.ticker IN ('COST','WMT','ROST','ORLY','SBUX','PEP','KDP','MDLZ','MNST','CCEP','TSLA')) > 0 THEN 'consumer'
         WHEN SUM(r.ticker IN ('BKNG','ABNB','MAR','DASH','MELI','PDD')) > 0 THEN 'consumer'
         WHEN SUM(r.ticker IN ('NFLX','TTWO','CMCSA','TMUS','TRI')) > 0 THEN 'communication'
         WHEN SUM(r.ticker IN ('ADP','PAYX','PYPL')) > 0 THEN 'financial_services'
         WHEN SUM(r.ticker IN ('LIN')) > 0 THEN 'basic_materials'
         ELSE 'other' END sector_code,
       CASE
         WHEN SUM(r.ticker IN ('NVDA','AMD','INTC','AVGO','QCOM','TXN','ADI','MCHP','MPWR','MRVL','NXPI','ARM','MU')) > 0 THEN 'semiconductors'
         WHEN SUM(r.ticker IN ('ASML','AMAT','LRCX','KLAC','TER','ALAB','LITE')) > 0 THEN 'semiconductor_equipment'
         WHEN SUM(r.ticker IN ('MSFT','ORCL','ADBE','ADSK','CDNS','SNPS','INTU','WDAY','PLTR','CRWD','PANW','FTNT','DDOG','APP','SHOP')) > 0 THEN 'software'
         WHEN SUM(r.ticker IN ('AMZN','GOOG','GOOGL','META','CRWV','NBIS')) > 0 THEN 'cloud_internet'
         WHEN SUM(r.ticker IN ('CSCO','AAPL','STX','WDC','SNDK','MSTR')) > 0 THEN 'technology_hardware'
         WHEN SUM(r.ticker IN ('AMGN','ALNY','GILD','MRNA','REGN','VRTX')) > 0 THEN 'biotechnology'
         WHEN SUM(r.ticker IN ('DXCM','IDXX','ISRG','GEHC')) > 0 THEN 'medical_devices'
         WHEN SUM(r.ticker IN ('AEP','CEG','EXC','XEL')) > 0 THEN 'utilities'
         WHEN SUM(r.ticker IN ('BKR','FANG')) > 0 THEN 'energy'
         WHEN SUM(r.ticker IN ('HON','HONA','AXON','CSX','FER','ODFL','PCAR','RKLB','SPCX','ROP','FAST','CTAS','CPRT')) > 0 THEN 'industrials'
         WHEN SUM(r.ticker IN ('COST','WMT','ROST','ORLY')) > 0 THEN 'retail'
         WHEN SUM(r.ticker IN ('SBUX','PEP','KDP','MDLZ','MNST','CCEP')) > 0 THEN 'consumer_staples'
         WHEN SUM(r.ticker IN ('TSLA')) > 0 THEN 'automotive'
         WHEN SUM(r.ticker IN ('BKNG','ABNB','MAR','DASH')) > 0 THEN 'travel_services'
         WHEN SUM(r.ticker IN ('MELI','PDD')) > 0 THEN 'ecommerce'
         WHEN SUM(r.ticker IN ('NFLX','TTWO','CMCSA')) > 0 THEN 'media_entertainment'
         WHEN SUM(r.ticker IN ('TMUS')) > 0 THEN 'telecom'
         WHEN SUM(r.ticker IN ('TRI')) > 0 THEN 'information_services'
         WHEN SUM(r.ticker IN ('ADP','PAYX','PYPL')) > 0 THEN 'financial_services'
         WHEN SUM(r.ticker IN ('LIN')) > 0 THEN 'chemicals'
         ELSE 'other' END industry_code,
       CASE
         WHEN SUM(r.ticker IN ('NVDA','AMD','INTC','AVGO','QCOM','TXN','ADI','MCHP','MPWR','MRVL','NXPI','ARM','MU','ASML','AMAT','LRCX','KLAC','TER','ALAB','LITE','CSCO','AAPL','STX','WDC','SNDK')) > 0 THEN 'hardware_cycle'
         WHEN SUM(r.ticker IN ('MSFT','ORCL','ADBE','ADSK','CDNS','SNPS','INTU','WDAY','PLTR','CRWD','PANW','FTNT','DDOG','APP','SHOP','AMZN','GOOG','GOOGL','META','CRWV','NBIS')) > 0 THEN 'digital_demand'
         WHEN SUM(r.ticker IN ('HON','HONA','AXON','CSX','FER','ODFL','PCAR','RKLB','SPCX','ROP','FAST','CTAS','CPRT','BKR','FANG','AEP','CEG','EXC','XEL')) > 0 THEN 'physical_economy'
         WHEN SUM(r.ticker IN ('COST','WMT','ROST','ORLY','SBUX','PEP','KDP','MDLZ','MNST','CCEP','TSLA','BKNG','ABNB','MAR','DASH','MELI','PDD')) > 0 THEN 'consumer_cycle'
         WHEN SUM(r.ticker IN ('AMGN','ALNY','GILD','MRNA','REGN','VRTX','DXCM','IDXX','ISRG','GEHC')) > 0 THEN 'defensive_growth'
         WHEN SUM(r.ticker IN ('LIN')) > 0 THEN 'physical_economy'
         ELSE 'services_cycle' END cycle_group,
       IF(SUM(r.ticker IN ('NVDA','AMD','AVGO','ARM','ASML','AMAT','LRCX','KLAC','ALAB','MRVL','MU','CRWV','NBIS','CSCO','LITE')) > 0,1,0),
       IF(SUM(r.ticker IN ('MSFT','ORCL','AMZN','GOOG','GOOGL','META','CRWV','NBIS')) > 0,1,0),
       'Cycle-oriented manual classification; review after Nasdaq-100 reconstitution'
FROM sec_company_reference r
WHERE r.cik IN (SELECT DISTINCT cik FROM sec_company_fact)
GROUP BY r.cik
ON DUPLICATE KEY UPDATE ticker=VALUES(ticker),company_name=VALUES(company_name),sector_code=VALUES(sector_code),industry_code=VALUES(industry_code),cycle_group=VALUES(cycle_group),ai_infrastructure_flag=VALUES(ai_infrastructure_flag),cloud_capex_flag=VALUES(cloud_capex_flag),is_enabled=1,notes=VALUES(notes);
