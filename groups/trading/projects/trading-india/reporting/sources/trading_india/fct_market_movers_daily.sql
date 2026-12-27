-- source extract for fct_market_movers_daily (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    mover_id,
    snapshot_date,
    tool,
    list_name,
    rank,
    tradingsymbol,
    instrument_id,
    company_name,
    last_price,
    percent_change,
    volume,
    year_high,
    year_low,
    exchange_code,
    in_research_universe
from marts.fct_market_movers_daily
