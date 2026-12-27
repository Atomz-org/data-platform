-- Coin mutual fund orders, as last seen (read only, ADR-0015). amount adds across orders.
select order_key, account_ref, order_id, order_date, order_timestamp, isin, fund, folio, status,
       transaction_type, purchase_type, units, amount, average_price,
       status = 'COMPLETE' as is_complete
from {{ ref('stg_kite__mf_orders') }}
