-- source extract for fct_broker_orders (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    order_key,
    order_id,
    account_ref,
    order_date,
    order_timestamp,
    tradingsymbol,
    exchange_code,
    status,
    transaction_type,
    quantity,
    filled_quantity,
    price,
    average_price,
    filled_value,
    is_complete,
    in_research_universe
from marts.fct_broker_orders
