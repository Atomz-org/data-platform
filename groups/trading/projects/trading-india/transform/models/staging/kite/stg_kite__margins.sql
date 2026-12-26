with src as (
    {{ optional_source('kite', 'kite_margins', {
        'funds_id': 'varchar', 'account_ref': 'varchar', 'snapshot_date': 'date',
        'segment': 'varchar', 'enabled': 'boolean', 'net': 'double', 'available_cash': 'double',
        'opening_balance': 'double', 'live_balance': 'double', 'collateral': 'double',
        'utilised_debits': 'double'}) }}
)
select funds_id, account_ref, snapshot_date, segment, enabled,
       round(net, 2) as net, round(available_cash, 2) as available_cash,
       round(opening_balance, 2) as opening_balance, round(live_balance, 2) as live_balance,
       round(collateral, 2) as collateral, round(utilised_debits, 2) as utilised_debits
from src
