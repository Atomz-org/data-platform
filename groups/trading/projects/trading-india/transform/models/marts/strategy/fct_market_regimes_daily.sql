select r.regime_id, r.index_code, r.regime_date, r.regime_label, r.stress_probability,
       r.garch_vol_forecast, r.garch_vol_forecast * sqrt(252) as garch_vol_annualized,
       m.volatility_state as rule_based_state
from {{ ref('stg_research_ledger__market_regimes') }} r
left join {{ ref('fct_market_state_daily') }} m on m.trade_date = r.regime_date
