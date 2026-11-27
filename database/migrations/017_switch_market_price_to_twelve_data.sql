USE macro_data;

-- Twelve Data Basic does not provide the previously used CME/CBOT futures.
-- ETF rows below are deliberately labelled as proxies; FX/crypto/metals/oil
-- use native Twelve Data pairs/spot series.
INSERT INTO market_price_reference
  (asset_code,source_code,source_symbol,return_direction,price_name,notes)
VALUES
('UST_2Y','twelve_data','SHY',1,'1-3Y US Treasury ETF','Twelve Data ETF proxy for 2Y Treasury futures'),
('UST_5Y','twelve_data','IEI',1,'3-7Y US Treasury ETF','Twelve Data ETF proxy for 5Y Treasury futures'),
('UST_10Y','twelve_data','IEF',1,'7-10Y US Treasury ETF','Twelve Data ETF proxy for 10Y Treasury futures'),
('UST_BOND','twelve_data','TLT',1,'20+Y US Treasury ETF','Twelve Data ETF proxy for US Treasury bond futures'),
('UST_ULTRA_BOND','twelve_data','EDV',1,'Extended Duration Treasury ETF','Twelve Data ETF proxy for Ultra Treasury futures'),
('SOFR_1M','twelve_data','BIL',1,'1-3M Treasury Bill ETF','Cash-rate proxy; not a SOFR futures contract'),
('SOFR_3M','twelve_data','SOFR',1,'SOFR ETF','SOFR-linked ETF proxy; not a SOFR futures contract'),
('EUR','twelve_data','EUR/USD',1,'EUR/USD',NULL),
('JPY','twelve_data','USD/JPY',-1,'USD/JPY','Return inverted to align with JPY strength'),
('GBP','twelve_data','GBP/USD',1,'GBP/USD',NULL),
('CHF','twelve_data','USD/CHF',-1,'USD/CHF','Return inverted to align with CHF strength'),
('AUD','twelve_data','AUD/USD',1,'AUD/USD',NULL),
('CAD','twelve_data','USD/CAD',-1,'USD/CAD','Return inverted to align with CAD strength'),
('DXY','twelve_data','UUP',1,'US Dollar Index Bullish Fund','ETF proxy for DXY'),
('SP500','twelve_data','SPY',1,'S&P 500 ETF','ETF proxy for S&P 500 index/futures'),
('NASDAQ100','twelve_data','QQQ',1,'Nasdaq 100 ETF','ETF proxy for Nasdaq 100 index/futures'),
('DOW','twelve_data','DIA',1,'Dow Jones ETF','ETF proxy for Dow index/futures'),
('RUSSELL2000','twelve_data','IWM',1,'Russell 2000 ETF','ETF proxy for Russell 2000 index/futures'),
('EURO_STOXX50','twelve_data','FEZ',1,'Euro Stoxx 50 ETF','US-listed ETF proxy'),
('DAX','twelve_data','EWG',1,'Germany Equity ETF','US-listed ETF proxy for DAX/Germany equities'),
('FTSE100','twelve_data','EWU',1,'United Kingdom Equity ETF','US-listed ETF proxy for FTSE 100/UK equities'),
('NIKKEI225','twelve_data','EWJ',1,'Japan Equity ETF','US-listed ETF proxy for Nikkei/Japan equities'),
('HANG_SENG','twelve_data','EWH',1,'Hong Kong Equity ETF','US-listed ETF proxy for Hang Seng/Hong Kong equities'),
('CSI300','twelve_data','ASHR',1,'China A-Shares ETF','US-listed ETF proxy for CSI 300/China A-shares'),
('NIFTY50','twelve_data','INDA',1,'India Equity ETF','US-listed ETF proxy for Nifty 50/India equities'),
('VIX','twelve_data','VIXY',1,'VIX Short-Term Futures ETF','VIX futures ETF proxy; not VIX spot'),
('BTC','twelve_data','BTC/USD',1,'Bitcoin USD',NULL),
('GOLD','twelve_data','XAU/USD',1,'Gold Spot USD',NULL),
('SILVER','twelve_data','XAG/USD',1,'Silver Spot USD',NULL),
('COPPER','twelve_data','HG1',1,'Copper Spot',NULL),
('WTI','twelve_data','WTI/USD',1,'WTI Crude Oil Spot',NULL),
('NATURAL_GAS','twelve_data','UNG',1,'US Natural Gas Fund','ETF proxy for natural gas futures'),
('CORN','twelve_data','CORN',1,'Corn Fund','ETF proxy for corn futures'),
('WHEAT','twelve_data','WEAT',1,'Wheat Fund','ETF proxy for wheat futures'),
('SOYBEANS','twelve_data','SOYB',1,'Soybean Fund','ETF proxy for soybean futures')
ON DUPLICATE KEY UPDATE
  source_code=VALUES(source_code), source_symbol=VALUES(source_symbol),
  return_direction=VALUES(return_direction), price_name=VALUES(price_name),
  notes=VALUES(notes), is_enabled=1;
