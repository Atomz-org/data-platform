-- Kite daily closes and log returns per symbol, for the portfolio review's risk
-- numbers (volatility, beta to NIFTY50, correlation). Unadjusted, as Kite serves them:
-- a split shows as a one-day jump, which the review filters (|log return| > 0.4).
select
    candle_id, tradingsymbol, trade_date, close_price, volume,
    ln(close_price / lag(close_price) over (partition by tradingsymbol order by trade_date)) as log_ret_1d
from {{ ref('stg_kite__candles') }}
