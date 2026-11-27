USE macro_data;
INSERT INTO market_price_reference(asset_code,source_code,source_symbol,return_direction,price_name,notes) VALUES
('UST_2Y','yahoo','ZT=F',1,'2-Year Treasury Note Futures',NULL),('UST_5Y','yahoo','ZF=F',1,'5-Year Treasury Note Futures',NULL),
('UST_10Y','yahoo','ZN=F',1,'10-Year Treasury Note Futures',NULL),('UST_BOND','yahoo','ZB=F',1,'US Treasury Bond Futures',NULL),
('UST_ULTRA_BOND','yahoo','UB=F',1,'Ultra US Treasury Bond Futures',NULL),('SOFR_1M','yahoo','SR1=F',1,'1-Month SOFR Futures',NULL),
('SOFR_3M','yahoo','SR3=F',1,'3-Month SOFR Futures',NULL),('EUR','yahoo','EURUSD=X',1,'EUR/USD',NULL),
('JPY','yahoo','JPY=X',-1,'USD/JPY','Return inverted to align with JPY futures'),('GBP','yahoo','GBPUSD=X',1,'GBP/USD',NULL),
('CHF','yahoo','CHF=X',-1,'USD/CHF','Return inverted to align with CHF futures'),('AUD','yahoo','AUDUSD=X',1,'AUD/USD',NULL),
('CAD','yahoo','CAD=X',-1,'USD/CAD','Return inverted to align with CAD futures'),('DXY','yahoo','DX-Y.NYB',1,'US Dollar Index',NULL),
('SP500','yahoo','ES=F',1,'E-mini S&P 500 Futures',NULL),('NASDAQ100','yahoo','NQ=F',1,'E-mini Nasdaq 100 Futures',NULL),
('DOW','yahoo','YM=F',1,'E-mini Dow Futures',NULL),('EURO_STOXX50','yahoo','^STOXX50E',1,'Euro Stoxx 50 Index',NULL),
('DAX','yahoo','^GDAXI',1,'DAX Index',NULL),('FTSE100','yahoo','^FTSE',1,'FTSE 100 Index',NULL),
('NIKKEI225','yahoo','^N225',1,'Nikkei 225 Index',NULL),('HANG_SENG','yahoo','^HSI',1,'Hang Seng Index',NULL),
('CSI300','yahoo','000300.SS',1,'CSI 300 Index',NULL),('NIFTY50','yahoo','^NSEI',1,'Nifty 50 Index',NULL),
('RUSSELL2000','yahoo','RTY=F',1,'E-mini Russell 2000 Futures',NULL),('VIX','yahoo','^VIX',1,'CBOE VIX Spot Index','Spot proxy; not VIX futures return'),
('BTC','yahoo','BTC-USD',1,'Bitcoin USD',NULL),
('GOLD','yahoo','GC=F',1,'Gold Futures',NULL),('SILVER','yahoo','SI=F',1,'Silver Futures',NULL),('COPPER','yahoo','HG=F',1,'Copper Futures',NULL),
('WTI','yahoo','CL=F',1,'WTI Crude Oil Futures',NULL),('NATURAL_GAS','yahoo','NG=F',1,'Natural Gas Futures',NULL),
('CORN','yahoo','ZC=F',1,'Corn Futures',NULL),('WHEAT','yahoo','ZW=F',1,'Wheat Futures',NULL),('SOYBEANS','yahoo','ZS=F',1,'Soybean Futures',NULL)
ON DUPLICATE KEY UPDATE source_symbol=VALUES(source_symbol),return_direction=VALUES(return_direction),price_name=VALUES(price_name),notes=VALUES(notes),is_enabled=1;
