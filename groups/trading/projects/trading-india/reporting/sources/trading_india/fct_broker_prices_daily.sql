-- source extract for fct_broker_prices_daily (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    candle_id,
    tradingsymbol,
    trade_date,
    close_price,
    log_ret_1d
from marts.fct_broker_prices_daily
