-- source extract for fct_mf_orders (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    order_key,
    order_id,
    account_ref,
    order_date,
    fund,
    status,
    transaction_type,
    units,
    amount,
    average_price,
    is_complete
from marts.fct_mf_orders
