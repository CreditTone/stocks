-- MySQL 8.0+. Treasury business layer. DTS amounts are USD millions;
-- auction amounts are source dollars.
USE macro_data;
CREATE TABLE IF NOT EXISTS treasury_liquidity (
 observation_date DATE NOT NULL,
 tga_closing_balance DECIMAL(30,2) NULL COMMENT 'USD millions',
 tga_daily_change DECIMAL(30,2) NULL,
 tga_5d_change DECIMAL(30,2) NULL,
 tga_20d_change DECIMAL(30,2) NULL,
 tga_deposits DECIMAL(30,2) NULL,
 tga_withdrawals DECIMAL(30,2) NULL,
 marketable_debt_issuance DECIMAL(30,2) NULL,
 marketable_debt_redemption DECIMAL(30,2) NULL,
 marketable_net_issuance DECIMAL(30,2) NULL,
 bill_net_issuance DECIMAL(30,2) NULL,
 note_net_issuance DECIMAL(30,2) NULL,
 bond_net_issuance DECIMAL(30,2) NULL,
 liquidity_effect DECIMAL(30,2) NULL COMMENT 'positive injects liquidity; equals negative TGA change',
 liquidity_signal ENUM('injection','neutral','drain','unknown') NOT NULL DEFAULT 'unknown',
 source_max_crawled_at DATETIME(6) NULL,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
 PRIMARY KEY(observation_date), KEY idx_tl_signal(observation_date,liquidity_signal)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS treasury_auction_signal (
 auction_id CHAR(64) NOT NULL, auction_date DATE NULL, cusip VARCHAR(16) NULL,
 security_type VARCHAR(64) NULL, security_term VARCHAR(64) NULL, duration_bucket ENUM('bill','front_coupon','intermediate_coupon','long_coupon','other') NOT NULL,
 offering_amt DECIMAL(30,2) NULL, bid_to_cover_ratio DECIMAL(20,8) NULL,
 direct_bidder_pct DECIMAL(20,8) NULL, indirect_bidder_pct DECIMAL(20,8) NULL, primary_dealer_pct DECIMAL(20,8) NULL,
 bid_to_cover_zscore DECIMAL(20,8) NULL, auction_strength_score DECIMAL(10,4) NULL,
 auction_signal ENUM('strong','neutral','weak','pending') NOT NULL,
 is_long_duration BOOLEAN NOT NULL DEFAULT 0,
 source_max_crawled_at DATETIME(6) NULL,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
 PRIMARY KEY(auction_id), KEY idx_tas_date(auction_date), KEY idx_tas_signal(auction_signal,auction_date)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS treasury_funding_pressure (
 week_start_date DATE NOT NULL, week_end_date DATE NOT NULL,
 tga_start_balance DECIMAL(30,2) NULL, tga_end_balance DECIMAL(30,2) NULL, tga_change DECIMAL(30,2) NULL,
 bill_issuance DECIMAL(30,2) NULL, bill_redemption DECIMAL(30,2) NULL, bill_net_issuance DECIMAL(30,2) NULL,
 note_issuance DECIMAL(30,2) NULL, note_redemption DECIMAL(30,2) NULL, note_net_issuance DECIMAL(30,2) NULL,
 bond_issuance DECIMAL(30,2) NULL, bond_redemption DECIMAL(30,2) NULL, bond_net_issuance DECIMAL(30,2) NULL,
 coupon_net_issuance DECIMAL(30,2) NULL, total_marketable_net_issuance DECIMAL(30,2) NULL,
 long_duration_auction_supply DECIMAL(30,2) NULL COMMENT 'auction source dollars',
 funding_pressure_score DECIMAL(10,4) NULL,
 funding_pressure_level ENUM('high','medium','low','unknown') NOT NULL,
 source_max_crawled_at DATETIME(6) NULL,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
 PRIMARY KEY(week_start_date), KEY idx_tfp_level(week_start_date,funding_pressure_level)
) ENGINE=InnoDB;
