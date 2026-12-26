-- source extract for fct_market_state_daily (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    market_state_id,
    index_code,
    trade_date,
    close_level,
    vol_21_annualized,
    vol_percentile_1y,
    trend_state,
    volatility_state
from marts.fct_market_state_daily
