-- source extract for fct_daily_bars (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    bar_id,
    instrument_id,
    trade_date,
    close_price,
    adj_close_price,
    volume,
    ret_1d,
    log_ret_1d
from marts.fct_daily_bars
