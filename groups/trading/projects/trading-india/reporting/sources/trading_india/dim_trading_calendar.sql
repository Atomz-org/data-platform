-- source extract for dim_trading_calendar (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    trade_date,
    session_index,
    is_month_end_session,
    is_week_end_session,
    days_since_prior_session
from marts.dim_trading_calendar
