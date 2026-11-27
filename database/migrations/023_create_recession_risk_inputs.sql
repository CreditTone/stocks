-- Recession/systemic-risk input observations. These are analysis-ready source
-- observations, not transient crawler payloads. Existing macro tables are not changed.
USE macro_data;

CREATE TABLE IF NOT EXISTS risk_indicator_observation_current (
    series_id VARCHAR(64) NOT NULL,
    observation_date DATE NOT NULL,
    value DECIMAL(38,12) NOT NULL,
    source_name VARCHAR(32) NOT NULL DEFAULT 'FRED',
    retrieved_at DATETIME(6) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (series_id, observation_date),
    KEY idx_risk_current_date (observation_date),
    KEY idx_risk_current_retrieved (retrieved_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS risk_indicator_observation_vintage (
    series_id VARCHAR(64) NOT NULL,
    observation_date DATE NOT NULL,
    realtime_start DATE NOT NULL,
    realtime_end DATE NOT NULL,
    value DECIMAL(38,12) NULL,
    is_missing BOOLEAN NOT NULL DEFAULT FALSE,
    source_name VARCHAR(32) NOT NULL DEFAULT 'ALFRED',
    retrieved_at DATETIME(6) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (series_id, observation_date, realtime_start),
    KEY idx_risk_vintage_asof (series_id, realtime_start, observation_date),
    KEY idx_risk_vintage_observation (observation_date),
    KEY idx_risk_vintage_retrieved (retrieved_at)
) ENGINE=InnoDB;
