-- U.S. Treasury Fiscal Data raw layer. Currency fields retain source units.
USE macro_data;
CREATE TABLE IF NOT EXISTS treasury_operating_cash_balance (
 record_date DATE NOT NULL, account_type VARCHAR(255) NOT NULL, src_line_nbr INT NOT NULL,
 close_today_bal DECIMAL(30,2) NULL, open_today_bal DECIMAL(30,2) NULL,
 open_month_bal DECIMAL(30,2) NULL, open_fiscal_year_bal DECIMAL(30,2) NULL,
 sub_table_name VARCHAR(255) NULL, raw_payload JSON NOT NULL, crawled_at DATETIME(6) NOT NULL,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
 PRIMARY KEY(record_date,account_type,src_line_nbr), KEY idx_tocb_account_date(account_type,record_date)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS treasury_public_debt_transaction (
 record_date DATE NOT NULL, src_line_nbr INT NOT NULL, transaction_type VARCHAR(64) NOT NULL,
 security_market VARCHAR(64) NOT NULL, security_type VARCHAR(128) NOT NULL, security_type_desc VARCHAR(255) NOT NULL,
 transaction_today_amt DECIMAL(30,2) NULL, transaction_mtd_amt DECIMAL(30,2) NULL, transaction_fytd_amt DECIMAL(30,2) NULL,
 raw_payload JSON NOT NULL, crawled_at DATETIME(6) NOT NULL,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
 PRIMARY KEY(record_date,src_line_nbr,transaction_type,security_market,security_type,security_type_desc), KEY idx_tpdt_date(record_date)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS treasury_security_auction (
 auction_id CHAR(64) NOT NULL, record_date DATE NOT NULL, cusip VARCHAR(16) NULL,
 security_type VARCHAR(64) NULL, security_desc VARCHAR(255) NULL, security_term VARCHAR(64) NULL, reopening VARCHAR(8) NULL,
 announcement_date DATE NULL, auction_date DATE NULL, issue_date DATE NULL, maturity_date DATE NULL,
 offering_amt DECIMAL(30,2) NULL, bid_to_cover_ratio DECIMAL(20,8) NULL,
 high_rate DECIMAL(20,8) NULL, high_yield DECIMAL(20,8) NULL, investment_rate DECIMAL(20,8) NULL, int_rate DECIMAL(20,8) NULL,
 total_awarded DECIMAL(30,2) NULL, total_tendered DECIMAL(30,2) NULL, direct_awarded DECIMAL(30,2) NULL,
 indirect_awarded DECIMAL(30,2) NULL, primary_dealer_awarded DECIMAL(30,2) NULL, soma_awarded DECIMAL(30,2) NULL,
 raw_payload JSON NOT NULL, crawled_at DATETIME(6) NOT NULL,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
 PRIMARY KEY(auction_id), KEY idx_tsa_auction_date(auction_date), KEY idx_tsa_cusip(cusip)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS treasury_upcoming_auction (
 upcoming_auction_id CHAR(64) NOT NULL, record_date DATE NOT NULL, cusip VARCHAR(16) NULL,
 security_type VARCHAR(64) NULL, security_term VARCHAR(64) NULL, reopening VARCHAR(8) NULL,
 offering_amt DECIMAL(30,2) NULL, announcement_date DATE NULL, auction_date DATE NULL, issue_date DATE NULL,
 raw_payload JSON NOT NULL, crawled_at DATETIME(6) NOT NULL,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
 PRIMARY KEY(upcoming_auction_id), KEY idx_tua_auction_date(auction_date)
) ENGINE=InnoDB;
