-- The net view only: day and net describe the same exposure and are never summed.
with src as (
    {{ optional_source('kite', 'kite_positions', {
        'position_id': 'varchar', 'account_ref': 'varchar', 'snapshot_date': 'date',
        'view': 'varchar', 'tradingsymbol': 'varchar', 'exchange': 'varchar', 'product': 'varchar',
        'quantity': 'double', 'overnight_quantity': 'double', 'average_price': 'double',
        'last_price': 'double', 'close_price': 'double', 'value': 'double', 'pnl': 'double',
        'm2m': 'double', 'unrealised': 'double', 'realised': 'double',
        'buy_quantity': 'double', 'sell_quantity': 'double'}) }}
)
select position_id, account_ref, snapshot_date, upper(tradingsymbol) as tradingsymbol,
       upper(exchange) as exchange_code, product, cast(quantity as bigint) as quantity,
       average_price, last_price, round(pnl, 2) as pnl, round(m2m, 2) as m2m,
       round(unrealised, 2) as unrealised_pnl, round(realised, 2) as realised_pnl
from src
where view = 'net'
