-- Coin mutual fund orders as last seen, one row per account and order (ADR-0015).
with src as (
    {{ optional_source('kite', 'kite_mf_orders', {
        'account_ref': 'varchar', 'snapshot_date': 'date', 'order_id': 'varchar',
        'tradingsymbol': 'varchar', 'fund': 'varchar', 'folio': 'varchar', 'status': 'varchar',
        'transaction_type': 'varchar', 'purchase_type': 'varchar', 'variety': 'varchar',
        'order_timestamp': 'varchar', 'quantity': 'double', 'amount': 'double',
        'average_price': 'double', 'last_price': 'double'}) }}
)
select
    account_ref || '|' || order_id as order_key, account_ref, order_id, snapshot_date as seen_on,
    try_cast(order_timestamp as timestamp)                                       as order_timestamp,
    coalesce(cast(try_cast(order_timestamp as timestamp) as date), snapshot_date) as order_date,
    tradingsymbol as isin, fund, folio, upper(status) as status,
    upper(transaction_type) as transaction_type, purchase_type, variety,
    quantity as units, round(amount, 2) as amount, average_price, last_price
from src
qualify row_number() over (partition by account_ref, order_id order by snapshot_date desc) = 1
