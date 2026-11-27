USE macro_data;
CREATE TABLE IF NOT EXISTS shiller_market_valuation (
    observation_month DATE NOT NULL,
    sp500_price DECIMAL(30,10) NULL,
    dividend DECIMAL(30,10) NULL,
    earnings DECIMAL(30,10) NULL,
    cpi DECIMAL(30,10) NULL,
    long_interest_rate DECIMAL(20,10) NULL,
    real_price DECIMAL(30,10) NULL,
    real_dividend DECIMAL(30,10) NULL,
    real_total_return_price DECIMAL(30,10) NULL,
    real_earnings DECIMAL(30,10) NULL,
    cape DECIMAL(20,10) NULL,
    total_return_cape DECIMAL(20,10) NULL,
    excess_cape_yield DECIMAL(20,10) NULL,
    source_url VARCHAR(1024) NOT NULL,
    source_updated_at DATETIME(6) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (observation_month), KEY idx_shiller_updated (source_updated_at)
) ENGINE=InnoDB;
