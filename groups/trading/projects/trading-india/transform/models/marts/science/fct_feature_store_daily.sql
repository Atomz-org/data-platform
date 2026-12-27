-- The feature store: every model and strategy reads its inputs from here.
-- One row per instrument per session. Features are defined once, in SQL, with
-- tests and lineage; Python never recomputes them (science/panel.py).
select
    b.instrument_id || '|' || cast(b.trade_date as varchar) as feature_id,
    b.instrument_id, b.trade_date, b.sector, b.data_mode,
    b.open_price, b.high_price, b.low_price, b.close_price, b.adj_close_price, b.volume,
    b.ret_1d,
    t.ret_5d, t.ret_21d, t.ret_63d, t.ret_126d, t.ret_252d, t.mom_12_1,
    t.vol_21, t.vol_63, t.parkinson_vol_21, t.atr_14_pct, t.rsi_14, t.bb_z_20, t.ppo_12_26,
    t.dist_52w_high, t.volume_z_21, t.ma_50_gap, t.ma_200_gap,
    m.beta_60, m.rel_strength_63, m.xs_rank_mom_12_1, m.xs_rank_vol_63
from {{ ref('fct_daily_bars') }} b
join {{ ref('int_features__technical') }} t using (bar_id)
join {{ ref('int_features__market_relative') }} m using (bar_id)
