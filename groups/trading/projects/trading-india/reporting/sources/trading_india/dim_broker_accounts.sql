-- source extract for dim_broker_accounts (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    account_ref,
    broker,
    has_fno_product,
    as_of_date
from marts.dim_broker_accounts
