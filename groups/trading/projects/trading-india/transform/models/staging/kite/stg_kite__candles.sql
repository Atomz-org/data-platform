with src as (
    {{ optional_source('kite', 'kite_candles', {
        'candle_id': 'varchar', 'tradingsymbol': 'varchar', 'trade_date': 'date',
        'open': 'double', 'high': 'double', 'low': 'double', 'close': 'double',
        'volume': 'bigint'}) }}
)
select candle_id, upper(tradingsymbol) as tradingsymbol, trade_date,
       open as open_price, high as high_price, low as low_price, close as close_price, volume
from src
where close > 0
