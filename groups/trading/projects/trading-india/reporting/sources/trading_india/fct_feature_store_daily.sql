-- source extract for fct_feature_store_daily (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    feature_id,
    instrument_id,
    trade_date,
    ret_1d,
    ret_5d,
    ret_21d,
    ret_63d,
    ret_126d,
    ret_252d,
    mom_12_1,
    vol_21,
    vol_63,
    parkinson_vol_21,
    atr_14_pct,
    rsi_14,
    bb_z_20,
    ppo_12_26,
    dist_52w_high,
    volume_z_21,
    ma_50_gap,
    ma_200_gap,
    beta_60,
    rel_strength_63,
    xs_rank_mom_12_1,
    xs_rank_vol_63
from marts.fct_feature_store_daily
