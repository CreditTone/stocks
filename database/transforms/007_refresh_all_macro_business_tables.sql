USE macro_data;

DROP PROCEDURE IF EXISTS refresh_all_macro_business_tables;
DELIMITER $$
CREATE PROCEDURE refresh_all_macro_business_tables(IN p_start_date DATE)
BEGIN
    SET p_start_date = COALESCE(p_start_date, DATE_SUB(CURDATE(), INTERVAL 90 DAY));
    CALL refresh_macro_interest_rate(p_start_date);
    CALL refresh_macro_inflation(p_start_date);
    CALL refresh_macro_labor_market(p_start_date);
    CALL refresh_macro_economic_activity(p_start_date);
    CALL refresh_macro_financial_condition(p_start_date);
    CALL refresh_macro_money_credit(p_start_date);
END$$
DELIMITER ;
