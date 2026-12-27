-- source extract for fct_stock_fundamentals_daily (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    fundamentals_id,
    snapshot_date,
    tradingsymbol,
    instrument_id,
    company_name,
    industry,
    desk_sector,
    sector_source,
    in_research_universe,
    pe_ratio,
    pb_ratio,
    dividend_yield,
    roe,
    eps,
    market_cap,
    last_price,
    year_high,
    year_low,
    target_price,
    target_upside,
    pe_ratio_key,
    dividend_yield_key
from marts.fct_stock_fundamentals_daily
