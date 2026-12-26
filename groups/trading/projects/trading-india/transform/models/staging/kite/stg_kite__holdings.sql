-- Kite's quantity excludes shares bought in the last session (T1); the position the
-- account carries is both.
with src as (
    {{ optional_source('kite', 'kite_holdings', {
        'holding_id': 'varchar', 'account_ref': 'varchar', 'snapshot_date': 'date',
        'tradingsymbol': 'varchar', 'exchange': 'varchar', 'isin': 'varchar',
        'instrument_token': 'bigint', 'product': 'varchar', 'quantity': 'double',
        't1_quantity': 'double', 'average_price': 'double', 'last_price': 'double',
        'close_price': 'double', 'pnl': 'double', 'day_change': 'double',
        'day_change_percentage': 'double'}) }}
)
select
    holding_id, account_ref, snapshot_date, upper(tradingsymbol) as tradingsymbol,
    upper(exchange) as exchange_code, isin, instrument_token, product,
    cast(coalesce(quantity, 0) + coalesce(t1_quantity, 0) as bigint) as quantity,
    average_price, last_price, close_price,
    round(pnl, 2)                         as reported_pnl,
    day_change,
    day_change_percentage / 100.0         as day_change_fraction
from src
where coalesce(quantity, 0) + coalesce(t1_quantity, 0) > 0
