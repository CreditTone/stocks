-- MySQL 8.0+
-- FRED/ALFRED economic time-series schema.
-- Time is stored in UTC. FRED observation_date is the measured period/date,
-- not the API retrieval date or the official release timestamp.

CREATE DATABASE IF NOT EXISTS macro_data
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;

USE macro_data;

CREATE TABLE IF NOT EXISTS data_source (
    source_id           SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
    source_code         VARCHAR(32) NOT NULL,
    source_name         VARCHAR(128) NOT NULL,
    base_url            VARCHAR(512) NULL,
    PRIMARY KEY (source_id),
    UNIQUE KEY uk_data_source_code (source_code)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS economic_category (
    category_id         SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
    category_code       VARCHAR(64) NOT NULL,
    category_name_zh    VARCHAR(128) NOT NULL,
    category_name_en    VARCHAR(128) NULL,
    sort_order          SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    PRIMARY KEY (category_id),
    UNIQUE KEY uk_category_code (category_code)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS economic_series (
    series_id                   VARCHAR(64) NOT NULL COMMENT 'FRED series id, e.g. DGS10',
    source_id                   SMALLINT UNSIGNED NOT NULL,
    category_id                 SMALLINT UNSIGNED NULL,
    title                       VARCHAR(512) NOT NULL,
    title_zh                    VARCHAR(256) NULL,
    frequency_code              VARCHAR(8) NOT NULL COMMENT 'D,W,BW,M,Q,SA,A,IRREG',
    frequency_name              VARCHAR(64) NULL,
    units                       VARCHAR(256) NOT NULL,
    units_short                 VARCHAR(64) NULL,
    seasonal_adjustment         VARCHAR(128) NULL,
    seasonal_adjustment_short   VARCHAR(16) NULL,
    observation_start           DATE NULL,
    observation_end             DATE NULL,
    fred_last_updated_at        DATETIME(6) NULL,
    notes                       TEXT NULL,
    source_name                 VARCHAR(255) NULL COMMENT 'Original agency shown by FRED',
    release_id                  INT UNSIGNED NULL,
    release_name                VARCHAR(255) NULL,
    is_active                   BOOLEAN NOT NULL DEFAULT TRUE,
    is_derived                  BOOLEAN NOT NULL DEFAULT FALSE,
    calculation_expression      VARCHAR(1024) NULL,
    expected_update_frequency   ENUM('intraday','daily','weekly','monthly','quarterly','annual','irregular') NULL,
    created_at                  DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at                  DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
                                           ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (series_id),
    KEY idx_series_category (category_id, is_active),
    KEY idx_series_updated (fred_last_updated_at),
    CONSTRAINT fk_series_source FOREIGN KEY (source_id) REFERENCES data_source(source_id),
    CONSTRAINT fk_series_category FOREIGN KEY (category_id) REFERENCES economic_category(category_id)
) ENGINE=InnoDB;

-- Immutable collection audit. One row per API call/file retrieval.
CREATE TABLE IF NOT EXISTS ingestion_run (
    run_id                  BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    source_id               SMALLINT UNSIGNED NOT NULL,
    endpoint                VARCHAR(255) NOT NULL,
    request_fingerprint     CHAR(64) NOT NULL COMMENT 'SHA-256 of normalized request parameters',
    request_params          JSON NULL,
    started_at              DATETIME(6) NOT NULL,
    completed_at            DATETIME(6) NULL,
    status                  ENUM('running','success','partial','failed') NOT NULL,
    http_status             SMALLINT UNSIGNED NULL,
    rows_received           INT UNSIGNED NOT NULL DEFAULT 0,
    rows_inserted           INT UNSIGNED NOT NULL DEFAULT 0,
    rows_updated            INT UNSIGNED NOT NULL DEFAULT 0,
    response_sha256         CHAR(64) NULL,
    raw_object_uri          VARCHAR(1024) NULL COMMENT 'Path/URI of raw JSON/CSV response',
    error_message           TEXT NULL,
    PRIMARY KEY (run_id),
    KEY idx_run_source_time (source_id, started_at),
    KEY idx_run_status_time (status, started_at),
    CONSTRAINT fk_run_source FOREIGN KEY (source_id) REFERENCES data_source(source_id)
) ENGINE=InnoDB;

-- Full ALFRED revision history (bitemporal-ish): observation_date = economic period;
-- realtime_start/realtime_end = period during which this value was known/valid.
CREATE TABLE IF NOT EXISTS economic_observation_vintage (
    series_id              VARCHAR(64) NOT NULL,
    observation_date       DATE NOT NULL,
    realtime_start         DATE NOT NULL,
    realtime_end           DATE NOT NULL DEFAULT '9999-12-31',
    value                  DECIMAL(30,10) NULL,
    value_text             VARCHAR(128) NULL COMMENT 'Original FRED value; dot means missing',
    is_missing             BOOLEAN NOT NULL DEFAULT FALSE,
    ingestion_run_id       BIGINT UNSIGNED NULL,
    retrieved_at           DATETIME(6) NOT NULL,
    created_at             DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (series_id, observation_date, realtime_start),
    KEY idx_vintage_asof (series_id, realtime_start, realtime_end, observation_date),
    KEY idx_vintage_retrieved (retrieved_at),
    KEY idx_vintage_run (ingestion_run_id),
    CONSTRAINT fk_vintage_series FOREIGN KEY (series_id) REFERENCES economic_series(series_id),
    CONSTRAINT fk_vintage_run FOREIGN KEY (ingestion_run_id) REFERENCES ingestion_run(run_id),
    CONSTRAINT chk_vintage_period CHECK (realtime_end >= realtime_start),
    CONSTRAINT chk_vintage_missing CHECK (
        (is_missing = TRUE AND value IS NULL) OR is_missing = FALSE
    )
) ENGINE=InnoDB;

-- Fast current snapshot. Upsert one row per series/date after each successful pull.
CREATE TABLE IF NOT EXISTS economic_observation_current (
    series_id              VARCHAR(64) NOT NULL,
    observation_date       DATE NOT NULL,
    value                  DECIMAL(30,10) NULL,
    value_text             VARCHAR(128) NULL,
    is_missing             BOOLEAN NOT NULL DEFAULT FALSE,
    latest_realtime_start  DATE NOT NULL,
    latest_realtime_end    DATE NOT NULL DEFAULT '9999-12-31',
    ingestion_run_id       BIGINT UNSIGNED NULL,
    retrieved_at           DATETIME(6) NOT NULL,
    updated_at             DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
                                       ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (series_id, observation_date),
    KEY idx_current_date (observation_date, series_id),
    KEY idx_current_retrieved (retrieved_at),
    CONSTRAINT fk_current_series FOREIGN KEY (series_id) REFERENCES economic_series(series_id),
    CONSTRAINT fk_current_run FOREIGN KEY (ingestion_run_id) REFERENCES ingestion_run(run_id)
) ENGINE=InnoDB;

-- Official release calendar/event. This is deliberately separate from observation_date.
CREATE TABLE IF NOT EXISTS economic_release_event (
    release_event_id       BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    source_id              SMALLINT UNSIGNED NOT NULL,
    fred_release_id        INT UNSIGNED NULL,
    release_name           VARCHAR(255) NOT NULL,
    release_date           DATE NOT NULL,
    release_time_utc       DATETIME(6) NULL COMMENT 'Populate from source agency when known',
    retrieved_at           DATETIME(6) NOT NULL,
    has_data               BOOLEAN NULL,
    ingestion_run_id       BIGINT UNSIGNED NULL,
    PRIMARY KEY (release_event_id),
    UNIQUE KEY uk_release_event (source_id, fred_release_id, release_date),
    KEY idx_release_time (release_date, release_time_utc),
    CONSTRAINT fk_release_source FOREIGN KEY (source_id) REFERENCES data_source(source_id),
    CONSTRAINT fk_release_run FOREIGN KEY (ingestion_run_id) REFERENCES ingestion_run(run_id)
) ENGINE=InnoDB;

-- Optional consensus/surprise layer. FRED normally does not supply consensus values.
CREATE TABLE IF NOT EXISTS economic_release_measure (
    release_event_id       BIGINT UNSIGNED NOT NULL,
    series_id              VARCHAR(64) NOT NULL,
    observation_date       DATE NOT NULL,
    actual_value           DECIMAL(30,10) NULL,
    previous_value         DECIMAL(30,10) NULL,
    revised_previous_value DECIMAL(30,10) NULL,
    consensus_value        DECIMAL(30,10) NULL,
    surprise_value         DECIMAL(30,10) GENERATED ALWAYS AS
                           (actual_value - consensus_value) STORED,
    surprise_std           DECIMAL(20,10) NULL COMMENT 'Standardized surprise computed by pipeline',
    PRIMARY KEY (release_event_id, series_id, observation_date),
    KEY idx_measure_series_date (series_id, observation_date),
    CONSTRAINT fk_measure_event FOREIGN KEY (release_event_id)
        REFERENCES economic_release_event(release_event_id),
    CONSTRAINT fk_measure_series FOREIGN KEY (series_id)
        REFERENCES economic_series(series_id)
) ENGINE=InnoDB;

-- Current values convenience view.
CREATE OR REPLACE VIEW v_economic_observation_latest AS
SELECT
    o.series_id,
    s.title,
    s.title_zh,
    s.frequency_code,
    s.units,
    s.seasonal_adjustment_short,
    o.observation_date,
    o.value,
    o.is_missing,
    o.latest_realtime_start,
    o.retrieved_at
FROM economic_observation_current o
JOIN economic_series s ON s.series_id = o.series_id
WHERE s.is_active = TRUE;
