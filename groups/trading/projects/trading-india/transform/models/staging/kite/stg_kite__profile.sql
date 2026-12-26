-- Entitlements only: the client ID, name and email were never landed (ADR-0010).
with src as (
    {{ optional_source('kite', 'kite_profile', {
        'profile_id': 'varchar', 'account_ref': 'varchar', 'snapshot_date': 'date',
        'broker': 'varchar', 'user_type': 'varchar', 'exchanges': 'varchar',
        'products': 'varchar', 'order_types': 'varchar'}) }}
)
select profile_id, account_ref, snapshot_date, broker, user_type, exchanges, products, order_types,
       coalesce(products like '%NRML%', false) as has_fno_product
from src
