-- MySQL 8.0+
-- Business-layer macro tables derived from economic_observation_current.
-- Values retain the units published by FRED. Percentage changes are stored in
-- percentage points: 3.25 means 3.25%, not 0.0325.

USE macro_data;

CREATE TABLE IF NOT EXISTS macro_interest_rate (
    observation_date DATE NOT NULL,
    fed_funds_effective_rate DECIMAL(30,10) NULL,
    fed_funds_monthly_rate DECIMAL(30,10) NULL,
    treasury_2y DECIMAL(30,10) NULL,
    treasury_5y DECIMAL(30,10) NULL,
    treasury_10y DECIMAL(30,10) NULL,
    treasury_30y DECIMAL(30,10) NULL,
    spread_2s10s DECIMAL(30,10) NULL,
    spread_3m10y DECIMAL(30,10) NULL,
    real_rate_5y DECIMAL(30,10) NULL,
    real_rate_10y DECIMAL(30,10) NULL,
    real_rate_30y DECIMAL(30,10) NULL,
    breakeven_inflation_5y DECIMAL(30,10) NULL,
    breakeven_inflation_10y DECIMAL(30,10) NULL,
    forward_inflation_5y5y DECIMAL(30,10) NULL,
    is_2s10s_inverted BOOLEAN NULL,
    is_3m10y_inverted BOOLEAN NULL,
    source_max_retrieved_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (observation_date),
    KEY idx_interest_updated (updated_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS macro_inflation (
    observation_date DATE NOT NULL,
    cpi_index DECIMAL(30,10) NULL,
    cpi_mom_pct DECIMAL(20,10) NULL,
    cpi_yoy_pct DECIMAL(20,10) NULL,
    core_cpi_index DECIMAL(30,10) NULL,
    core_cpi_mom_pct DECIMAL(20,10) NULL,
    core_cpi_yoy_pct DECIMAL(20,10) NULL,
    pce_index DECIMAL(30,10) NULL,
    pce_mom_pct DECIMAL(20,10) NULL,
    pce_yoy_pct DECIMAL(20,10) NULL,
    core_pce_index DECIMAL(30,10) NULL,
    core_pce_mom_pct DECIMAL(20,10) NULL,
    core_pce_yoy_pct DECIMAL(20,10) NULL,
    ppi_final_demand_index DECIMAL(30,10) NULL,
    ppi_mom_pct DECIMAL(20,10) NULL,
    ppi_yoy_pct DECIMAL(20,10) NULL,
    source_max_retrieved_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (observation_date),
    KEY idx_inflation_updated (updated_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS macro_labor_market (
    observation_date DATE NOT NULL,
    nonfarm_payrolls DECIMAL(30,10) NULL,
    nonfarm_payrolls_change DECIMAL(30,10) NULL,
    nonfarm_payrolls_yoy_change DECIMAL(30,10) NULL,
    unemployment_rate DECIMAL(30,10) NULL,
    job_openings DECIMAL(30,10) NULL,
    job_openings_mom_change DECIMAL(30,10) NULL,
    job_openings_yoy_change DECIMAL(30,10) NULL,
    source_max_retrieved_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (observation_date),
    KEY idx_labor_updated (updated_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS macro_economic_activity (
    observation_date DATE NOT NULL,
    industrial_production_index DECIMAL(30,10) NULL,
    industrial_production_mom_pct DECIMAL(20,10) NULL,
    industrial_production_yoy_pct DECIMAL(20,10) NULL,
    capacity_utilization DECIMAL(30,10) NULL,
    capacity_utilization_mom_change DECIMAL(30,10) NULL,
    capacity_utilization_yoy_change DECIMAL(30,10) NULL,
    source_max_retrieved_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (observation_date),
    KEY idx_activity_updated (updated_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS macro_financial_condition (
    observation_date DATE NOT NULL,
    nfci DECIMAL(30,10) NULL,
    adjusted_nfci DECIMAL(30,10) NULL,
    stlouis_financial_stress DECIMAL(30,10) NULL,
    investment_grade_oas DECIMAL(30,10) NULL,
    high_yield_oas DECIMAL(30,10) NULL,
    high_yield_ig_spread DECIMAL(30,10) NULL,
    source_max_retrieved_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (observation_date),
    KEY idx_financial_updated (updated_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS macro_money_credit (
    observation_date DATE NOT NULL,
    m2 DECIMAL(30,10) NULL,
    m2_mom_pct DECIMAL(20,10) NULL,
    m2_yoy_pct DECIMAL(20,10) NULL,
    bank_credit DECIMAL(30,10) NULL,
    bank_credit_wow_pct DECIMAL(20,10) NULL,
    bank_credit_yoy_pct DECIMAL(20,10) NULL,
    source_max_retrieved_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (observation_date),
    KEY idx_money_updated (updated_at)
) ENGINE=InnoDB;
