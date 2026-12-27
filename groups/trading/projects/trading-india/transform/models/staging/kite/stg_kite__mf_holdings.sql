with src as (
    {{ optional_source('kite', 'kite_mf_holdings', {
        'holding_id': 'varchar', 'account_ref': 'varchar', 'snapshot_date': 'date',
        'tradingsymbol': 'varchar', 'fund': 'varchar', 'folio': 'varchar', 'quantity': 'double',
        'average_price': 'double', 'last_price': 'double', 'pnl': 'double'}) }}
)
select holding_id, account_ref, snapshot_date, tradingsymbol, fund, folio,
       quantity as units, average_price, last_price, round(pnl, 2) as reported_pnl
from src
where coalesce(quantity, 0) > 0
