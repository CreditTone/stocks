USE macro_data;

ALTER TABLE global_cycle_report
    ADD COLUMN ai_macro_analysis LONGTEXT NULL AFTER report_json,
    ADD COLUMN ai_operation_direction LONGTEXT NULL AFTER ai_macro_analysis,
    ADD COLUMN ai_model VARCHAR(128) NULL AFTER ai_operation_direction,
    ADD COLUMN ai_generated_at DATETIME(6) NULL AFTER ai_model;
