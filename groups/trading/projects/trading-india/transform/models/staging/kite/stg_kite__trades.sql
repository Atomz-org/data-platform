-- Fills, one row per account, exchange and trade ID (ADR-0015).
with src as (
    {{ optional_source('kite', 'kite_trades', {
        'account_ref': 'varchar', 'snapshot_date': 'date',
        'trade_id': 'varchar', 'order_id': 'varchar', 'tradingsymbol': 'varchar',
        'exchange': 'varchar', 'transaction_type': 'varchar', 'product': 'varchar',
        'fill_timestamp': 'varchar', 'quantity': 'double', 'average_price': 'double'}) }}
)
select
    account_ref || '|' || exchange || '|' || trade_id as trade_key, account_ref, trade_id,
    account_ref || '|' || order_id as order_key, order_id,
    try_cast(fill_timestamp as timestamp)                    as fill_timestamp,
    coalesce(cast(try_cast(fill_timestamp as timestamp) as date), snapshot_date) as trade_date,
    upper(tradingsymbol) as tradingsymbol, upper(exchange) as exchange_code,
    upper(transaction_type) as transaction_type, upper(product) as product,
    cast(quantity as bigint) as quantity, average_price
from src
qualify row_number() over (partition by account_ref, exchange, trade_id order by snapshot_date desc) = 1
