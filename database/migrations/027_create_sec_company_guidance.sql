USE macro_data;
CREATE TABLE IF NOT EXISTS sec_company_guidance (
    guidance_id CHAR(64) NOT NULL,
    cik CHAR(10) NOT NULL,
    ticker VARCHAR(16) NULL,
    company_name VARCHAR(255) NULL,
    filing_date DATE NOT NULL,
    form VARCHAR(16) NOT NULL,
    accession_number VARCHAR(32) NOT NULL,
    document_name VARCHAR(255) NOT NULL,
    topic VARCHAR(64) NOT NULL,
    direction ENUM('raised','lowered','positive','negative','mixed','neutral','unknown') NOT NULL DEFAULT 'unknown',
    excerpt TEXT NOT NULL,
    source_url VARCHAR(1024) NOT NULL,
    extraction_method VARCHAR(64) NOT NULL DEFAULT 'keyword_context_v1',
    confidence DECIMAL(8,4) NULL,
    source_updated_at DATETIME(6) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (guidance_id),
    KEY idx_guidance_company_date (cik, filing_date),
    KEY idx_guidance_topic_date (topic, filing_date),
    KEY idx_guidance_ticker_date (ticker, filing_date)
) ENGINE=InnoDB;
