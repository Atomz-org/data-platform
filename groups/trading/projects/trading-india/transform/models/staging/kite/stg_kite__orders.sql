-- Orders as last seen, one row per account and order. Kite answers /orders with the day's
-- orders only, so the history is what the daily pulls kept (ADR-0015).
with src as (
    {{ optional_source('kite', 'kite_orders', {
        'account_ref': 'varchar', 'snapshot_date': 'date',
        'order_id': 'varchar', 'parent_order_id': 'varchar', 'status': 'varchar',
        'status_message': 'varchar', 'variety': 'varchar', 'tradingsymbol': 'varchar',
        'exchange': 'varchar', 'transaction_type': 'varchar', 'order_type': 'varchar',
        'product': 'varchar', 'validity': 'varchar', 'order_timestamp': 'varchar',
        'quantity': 'double', 'price': 'double', 'trigger_price': 'double',
        'average_price': 'double', 'filled_quantity': 'double', 'pending_quantity': 'double',
        'cancelled_quantity': 'double'}) }}
)
select
    account_ref || '|' || order_id as order_key, account_ref, order_id, parent_order_id,
    snapshot_date as seen_on,
    try_cast(order_timestamp as timestamp)                   as order_timestamp,
    cast(try_cast(order_timestamp as timestamp) as date)     as order_date,
    upper(tradingsymbol) as tradingsymbol, upper(exchange) as exchange_code,
    upper(status) as status, status_message, variety, upper(transaction_type) as transaction_type,
    upper(order_type) as order_type, upper(product) as product, validity,
    cast(quantity as bigint) as quantity, cast(filled_quantity as bigint) as filled_quantity,
    cast(pending_quantity as bigint) as pending_quantity,
    cast(cancelled_quantity as bigint) as cancelled_quantity,
    price, trigger_price, average_price
from src
qualify row_number() over (partition by account_ref, order_id order by snapshot_date desc) = 1
