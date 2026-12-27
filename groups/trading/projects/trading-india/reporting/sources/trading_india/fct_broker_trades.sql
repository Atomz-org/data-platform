-- source extract for fct_broker_trades (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    trade_key,
    trade_id,
    order_key,
    account_ref,
    trade_date,
    fill_timestamp,
    tradingsymbol,
    transaction_type,
    quantity,
    average_price,
    trade_value,
    in_research_universe
from marts.fct_broker_trades
