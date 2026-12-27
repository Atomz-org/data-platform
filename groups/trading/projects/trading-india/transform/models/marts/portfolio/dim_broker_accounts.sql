-- One row per account: its latest entitlements.
select account_ref, broker, user_type, exchanges, products, order_types, has_fno_product,
       snapshot_date as as_of_date
from {{ ref('stg_kite__profile') }}
qualify row_number() over (partition by account_ref order by snapshot_date desc) = 1
