-- One row per instrument per session: adjusted prices and returns, with sector.
select
    a.bar_id, a.instrument_id, a.trade_date, i.sector, a.data_mode, a.currency_code,
    a.open_price, a.high_price, a.low_price, a.close_price, a.adj_close_price,
    a.adj_open_price, a.adj_high_price, a.adj_low_price, a.volume,
    a.ret_1d, a.log_ret_1d, a.overnight_ret, a.intraday_ret
from {{ ref('int_bars__adjusted_returns') }} a
left join {{ ref('instruments') }} i using (instrument_id)
