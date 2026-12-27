-- GTTs standing in the account per snapshot date, with their first leg (ADR-0015).
with src as (
    {{ optional_source('kite', 'kite_gtt_triggers', {
        'account_ref': 'varchar', 'snapshot_date': 'date', 'gtt_id': 'varchar',
        'trigger_type': 'varchar', 'status': 'varchar', 'tradingsymbol': 'varchar',
        'exchange': 'varchar', 'trigger_values': 'varchar', 'last_price': 'double', 'legs': 'bigint',
        'leg_transaction_type': 'varchar', 'leg_product': 'varchar', 'leg_quantity': 'double',
        'created_at': 'varchar', 'expires_at': 'varchar'}) }}
)
select
    cast(snapshot_date as varchar) || '|' || account_ref || '|' || gtt_id as gtt_key, account_ref, gtt_id,
    snapshot_date, lower(trigger_type) as trigger_type, lower(status) as status,
    upper(tradingsymbol) as tradingsymbol, upper(exchange) as exchange_code, trigger_values,
    last_price, legs, upper(leg_transaction_type) as leg_transaction_type,
    upper(leg_product) as leg_product, cast(leg_quantity as bigint) as leg_quantity,
    try_cast(created_at as timestamp) as created_at, try_cast(expires_at as timestamp) as expires_at
from src
