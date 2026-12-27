-- source extract for fct_market_regimes_daily (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    regime_id
from marts.fct_market_regimes_daily
