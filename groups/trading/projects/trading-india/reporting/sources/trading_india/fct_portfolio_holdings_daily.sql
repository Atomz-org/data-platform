-- source extract for fct_portfolio_holdings_daily (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    holding_id,
    account_ref,
    snapshot_date,
    tradingsymbol,
    quantity,
    average_price,
    last_price,
    market_value,
    cost_value,
    unrealised_pnl,
    return_on_cost,
    day_change_fraction,
    portfolio_weight,
    sector,
    in_research_universe
from marts.fct_portfolio_holdings_daily
