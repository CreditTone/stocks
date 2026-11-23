-- Federal Reserve Board official-site raw layer.
-- One spider writes one table; all writes are idempotent.

USE macro_data;

CREATE TABLE IF NOT EXISTS fed_fomc_meeting (
    meeting_id VARCHAR(32) NOT NULL,
    meeting_year SMALLINT NOT NULL,
    meeting_month_label VARCHAR(32) NOT NULL,
    meeting_start_date DATE NOT NULL,
    meeting_end_date DATE NOT NULL,
    has_sep TINYINT(1) NOT NULL DEFAULT 0,
    statement_url VARCHAR(512) NULL,
    implementation_note_url VARCHAR(512) NULL,
    press_conference_url VARCHAR(512) NULL,
    minutes_url VARCHAR(512) NULL,
    sep_html_url VARCHAR(512) NULL,
    sep_pdf_url VARCHAR(512) NULL,
    source_url VARCHAR(512) NOT NULL,
    source_text MEDIUMTEXT NULL,
    content_hash CHAR(64) NOT NULL,
    crawled_at DATETIME(6) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (meeting_id),
    KEY idx_fomc_meeting_end_date (meeting_end_date),
    KEY idx_fomc_meeting_year (meeting_year)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS fed_economic_projection (
    projection_date DATE NOT NULL,
    meeting_id VARCHAR(32) NULL,
    title VARCHAR(512) NULL,
    projection_years_json JSON NULL,
    summary_table_json JSON NULL,
    dot_plot_json JSON NULL,
    tables_json JSON NOT NULL,
    source_url VARCHAR(512) NOT NULL,
    pdf_url VARCHAR(512) NULL,
    content_hash CHAR(64) NOT NULL,
    crawled_at DATETIME(6) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (projection_date),
    KEY idx_projection_meeting (meeting_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS fed_speech (
    speech_id VARCHAR(80) NOT NULL,
    speech_date DATE NOT NULL,
    title VARCHAR(1000) NOT NULL,
    speaker_name VARCHAR(255) NULL,
    speaker_role VARCHAR(255) NULL,
    event_name VARCHAR(1000) NULL,
    location VARCHAR(1000) NULL,
    speech_type VARCHAR(64) NOT NULL DEFAULT 'speech',
    content LONGTEXT NULL,
    source_url VARCHAR(512) NOT NULL,
    attachment_urls_json JSON NULL,
    content_hash CHAR(64) NOT NULL,
    crawled_at DATETIME(6) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (speech_id),
    UNIQUE KEY uk_fed_speech_url (source_url),
    KEY idx_fed_speech_date (speech_date),
    KEY idx_fed_speech_speaker (speaker_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS fed_event_calendar (
    event_id CHAR(64) NOT NULL,
    event_date DATE NOT NULL,
    event_time_text VARCHAR(128) NULL,
    event_type VARCHAR(128) NULL,
    title VARCHAR(1000) NOT NULL,
    speaker_name VARCHAR(255) NULL,
    location VARCHAR(1000) NULL,
    description TEXT NULL,
    event_url VARCHAR(512) NULL,
    live_url VARCHAR(512) NULL,
    source_url VARCHAR(512) NOT NULL,
    source_text MEDIUMTEXT NULL,
    content_hash CHAR(64) NOT NULL,
    crawled_at DATETIME(6) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (event_id),
    KEY idx_fed_event_date (event_date),
    KEY idx_fed_event_type (event_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
