USE macro_data;
DROP PROCEDURE IF EXISTS refresh_treasury_business_tables;
DELIMITER $$
CREATE PROCEDURE refresh_treasury_business_tables(IN p_start_date DATE)
BEGIN
 SET p_start_date=COALESCE(p_start_date,'1900-01-01');

 INSERT INTO treasury_liquidity
 (observation_date,tga_closing_balance,tga_daily_change,tga_5d_change,tga_20d_change,tga_deposits,tga_withdrawals,
 marketable_debt_issuance,marketable_debt_redemption,marketable_net_issuance,bill_net_issuance,note_net_issuance,bond_net_issuance,
 liquidity_effect,liquidity_signal,source_max_crawled_at)
 WITH cash AS (
  SELECT record_date,
   MAX(CASE WHEN account_type='Treasury General Account (TGA) Closing Balance' THEN open_today_bal
            WHEN account_type='Treasury General Account (TGA)' THEN close_today_bal
            WHEN account_type='Federal Reserve Account' THEN close_today_bal END) tga,
   MAX(CASE WHEN account_type='Total TGA Deposits (Table II)' THEN open_today_bal END) deposits,
   MAX(CASE WHEN account_type='Total TGA Withdrawals (Table II) (-)' THEN open_today_bal END) withdrawals,
   MAX(crawled_at) crawled_at
  FROM treasury_operating_cash_balance GROUP BY record_date
 ), debt AS (
  SELECT record_date,
   SUM(CASE WHEN transaction_type='Issues' AND security_market='Marketable' AND security_type IN('Bills','Notes','Bonds') THEN transaction_today_amt ELSE 0 END) issuance,
   SUM(CASE WHEN transaction_type='Redemptions' AND security_market='Marketable' AND security_type IN('Bills','Notes','Bonds') THEN transaction_today_amt ELSE 0 END) redemption,
   SUM(CASE WHEN security_type='Bills' THEN IF(transaction_type='Issues',transaction_today_amt,-transaction_today_amt) ELSE 0 END) bill_net,
   SUM(CASE WHEN security_type='Notes' THEN IF(transaction_type='Issues',transaction_today_amt,-transaction_today_amt) ELSE 0 END) note_net,
   SUM(CASE WHEN security_type='Bonds' THEN IF(transaction_type='Issues',transaction_today_amt,-transaction_today_amt) ELSE 0 END) bond_net,
   MAX(crawled_at) crawled_at
  FROM treasury_public_debt_transaction WHERE security_market='Marketable' GROUP BY record_date
 ), combined AS (
  SELECT c.record_date,c.tga,c.deposits,c.withdrawals,d.issuance,d.redemption,d.bill_net,d.note_net,d.bond_net,
   GREATEST(c.crawled_at,d.crawled_at) crawled_at
  FROM cash c LEFT JOIN debt d USING(record_date) WHERE c.tga IS NOT NULL
 ), calc AS (
  SELECT combined.*,
   tga-LAG(tga) OVER(ORDER BY record_date) d1,
   tga-LAG(tga,5) OVER(ORDER BY record_date) d5,
   tga-LAG(tga,20) OVER(ORDER BY record_date) d20
  FROM combined
 )
 SELECT record_date,tga,d1,d5,d20,deposits,withdrawals,issuance,redemption,issuance-redemption,bill_net,note_net,bond_net,-d1,
  CASE WHEN d1 IS NULL THEN 'unknown' WHEN d1<=-10000 THEN 'injection' WHEN d1>=10000 THEN 'drain' ELSE 'neutral' END,crawled_at
 FROM calc WHERE record_date>=p_start_date
 ON DUPLICATE KEY UPDATE tga_closing_balance=VALUES(tga_closing_balance),tga_daily_change=VALUES(tga_daily_change),tga_5d_change=VALUES(tga_5d_change),tga_20d_change=VALUES(tga_20d_change),tga_deposits=VALUES(tga_deposits),tga_withdrawals=VALUES(tga_withdrawals),marketable_debt_issuance=VALUES(marketable_debt_issuance),marketable_debt_redemption=VALUES(marketable_debt_redemption),marketable_net_issuance=VALUES(marketable_net_issuance),bill_net_issuance=VALUES(bill_net_issuance),note_net_issuance=VALUES(note_net_issuance),bond_net_issuance=VALUES(bond_net_issuance),liquidity_effect=VALUES(liquidity_effect),liquidity_signal=VALUES(liquidity_signal),source_max_crawled_at=VALUES(source_max_crawled_at);

 INSERT INTO treasury_auction_signal
 (auction_id,auction_date,cusip,security_type,security_term,duration_bucket,offering_amt,bid_to_cover_ratio,direct_bidder_pct,indirect_bidder_pct,primary_dealer_pct,bid_to_cover_zscore,auction_strength_score,auction_signal,is_long_duration,source_max_crawled_at)
 WITH base AS (
  SELECT a.*,
   CASE WHEN security_type='Bill' THEN 'bill'
        WHEN security_type='Note' AND security_term REGEXP '(^2-Year|^3-Year)' THEN 'front_coupon'
        WHEN security_type='Note' AND security_term REGEXP '(^5-Year|^7-Year)' THEN 'intermediate_coupon'
        WHEN security_type='Bond' OR security_term REGEXP '(^10-Year|^9-Year)' THEN 'long_coupon' ELSE 'other' END bucket,
   direct_awarded/NULLIF(total_awarded,0)*100 direct_pct,
   indirect_awarded/NULLIF(total_awarded,0)*100 indirect_pct,
   primary_dealer_awarded/NULLIF(total_awarded,0)*100 dealer_pct
  FROM treasury_security_auction a
  WHERE a.record_date>=p_start_date
 ), stats AS (
  SELECT base.*,
   AVG(bid_to_cover_ratio) OVER(PARTITION BY bucket ORDER BY auction_date,auction_id ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING) btc_avg,
   STDDEV_SAMP(bid_to_cover_ratio) OVER(PARTITION BY bucket ORDER BY auction_date,auction_id ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING) btc_std,
   AVG(indirect_pct) OVER(PARTITION BY bucket ORDER BY auction_date,auction_id ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING) ind_avg,
   AVG(dealer_pct) OVER(PARTITION BY bucket ORDER BY auction_date,auction_id ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING) dealer_avg
  FROM base
 ), scored AS (
  SELECT stats.*,(bid_to_cover_ratio-btc_avg)/NULLIF(btc_std,0) z,
   LEAST(100,GREATEST(0,50 + COALESCE((bid_to_cover_ratio-btc_avg)/NULLIF(btc_std,0)*15,0) + COALESCE((indirect_pct-ind_avg)*0.5,0) - COALESCE((dealer_pct-dealer_avg)*0.5,0))) score
  FROM stats
 )
 SELECT auction_id,auction_date,cusip,security_type,security_term,bucket,offering_amt,bid_to_cover_ratio,direct_pct,indirect_pct,dealer_pct,z,
  CASE WHEN bid_to_cover_ratio IS NULL THEN NULL ELSE score END,
  CASE WHEN bid_to_cover_ratio IS NULL THEN 'pending' WHEN score>=60 THEN 'strong' WHEN score<40 THEN 'weak' ELSE 'neutral' END,
  bucket='long_coupon',crawled_at
 FROM scored
 ON DUPLICATE KEY UPDATE bid_to_cover_ratio=VALUES(bid_to_cover_ratio),direct_bidder_pct=VALUES(direct_bidder_pct),indirect_bidder_pct=VALUES(indirect_bidder_pct),primary_dealer_pct=VALUES(primary_dealer_pct),bid_to_cover_zscore=VALUES(bid_to_cover_zscore),auction_strength_score=VALUES(auction_strength_score),auction_signal=VALUES(auction_signal),is_long_duration=VALUES(is_long_duration),source_max_crawled_at=VALUES(source_max_crawled_at);

 INSERT INTO treasury_funding_pressure
 (week_start_date,week_end_date,tga_start_balance,tga_end_balance,tga_change,bill_issuance,bill_redemption,bill_net_issuance,note_issuance,note_redemption,note_net_issuance,bond_issuance,bond_redemption,bond_net_issuance,coupon_net_issuance,total_marketable_net_issuance,long_duration_auction_supply,funding_pressure_score,funding_pressure_level,source_max_crawled_at)
 WITH daily AS (
  SELECT observation_date AS record_date,DATE_SUB(observation_date,INTERVAL WEEKDAY(observation_date) DAY) ws,tga_closing_balance,
   bill_net_issuance,note_net_issuance,bond_net_issuance,marketable_net_issuance,source_max_crawled_at
  FROM treasury_liquidity
 ), debt_detail AS (
  SELECT DATE_SUB(record_date,INTERVAL WEEKDAY(record_date) DAY) ws,
   SUM(CASE WHEN security_type='Bills' AND transaction_type='Issues' THEN transaction_today_amt ELSE 0 END) bill_i,
   SUM(CASE WHEN security_type='Bills' AND transaction_type='Redemptions' THEN transaction_today_amt ELSE 0 END) bill_r,
   SUM(CASE WHEN security_type='Notes' AND transaction_type='Issues' THEN transaction_today_amt ELSE 0 END) note_i,
   SUM(CASE WHEN security_type='Notes' AND transaction_type='Redemptions' THEN transaction_today_amt ELSE 0 END) note_r,
   SUM(CASE WHEN security_type='Bonds' AND transaction_type='Issues' THEN transaction_today_amt ELSE 0 END) bond_i,
   SUM(CASE WHEN security_type='Bonds' AND transaction_type='Redemptions' THEN transaction_today_amt ELSE 0 END) bond_r
  FROM treasury_public_debt_transaction WHERE security_market='Marketable' GROUP BY ws
 ), weekly AS (
  SELECT ws,MAX(record_date) we,
   SUBSTRING_INDEX(GROUP_CONCAT(tga_closing_balance ORDER BY record_date),',',1)+0 tga_start,
   SUBSTRING_INDEX(GROUP_CONCAT(tga_closing_balance ORDER BY record_date DESC),',',1)+0 tga_end,
   SUM(bill_net_issuance) bill_net,SUM(note_net_issuance) note_net,SUM(bond_net_issuance) bond_net,SUM(marketable_net_issuance) total_net,
   MAX(source_max_crawled_at) crawled_at
  FROM daily GROUP BY ws
 ), supply AS (
  SELECT DATE_SUB(auction_date,INTERVAL WEEKDAY(auction_date) DAY) ws,SUM(offering_amt) long_supply
  FROM treasury_auction_signal WHERE is_long_duration=1 GROUP BY ws
 ), calc AS (
  SELECT w.*,d.bill_i,d.bill_r,d.note_i,d.note_r,d.bond_i,d.bond_r,s.long_supply,
   (w.tga_end-w.tga_start) tga_delta,
   LEAST(100,GREATEST(0,50 + COALESCE((w.tga_end-w.tga_start)/10000,0) + COALESCE(w.total_net/25000,0) + COALESCE(s.long_supply/10000000000,0))) score
  FROM weekly w LEFT JOIN debt_detail d USING(ws) LEFT JOIN supply s USING(ws)
 )
 SELECT ws,we,tga_start,tga_end,tga_delta,bill_i,bill_r,bill_net,note_i,note_r,note_net,bond_i,bond_r,bond_net,note_net+bond_net,total_net,long_supply,score,
  CASE WHEN score>=65 THEN 'high' WHEN score>=45 THEN 'medium' ELSE 'low' END,crawled_at
 FROM calc WHERE we>=p_start_date
 ON DUPLICATE KEY UPDATE week_end_date=VALUES(week_end_date),tga_start_balance=VALUES(tga_start_balance),tga_end_balance=VALUES(tga_end_balance),tga_change=VALUES(tga_change),bill_issuance=VALUES(bill_issuance),bill_redemption=VALUES(bill_redemption),bill_net_issuance=VALUES(bill_net_issuance),note_issuance=VALUES(note_issuance),note_redemption=VALUES(note_redemption),note_net_issuance=VALUES(note_net_issuance),bond_issuance=VALUES(bond_issuance),bond_redemption=VALUES(bond_redemption),bond_net_issuance=VALUES(bond_net_issuance),coupon_net_issuance=VALUES(coupon_net_issuance),total_marketable_net_issuance=VALUES(total_marketable_net_issuance),long_duration_auction_supply=VALUES(long_duration_auction_supply),funding_pressure_score=VALUES(funding_pressure_score),funding_pressure_level=VALUES(funding_pressure_level),source_max_crawled_at=VALUES(source_max_crawled_at);
END$$
DELIMITER ;
CALL refresh_treasury_business_tables('1900-01-01');
