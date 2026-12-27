select
    t.trial_id, t.strategy_id, s.family, t.revision, t.stage, t.verdict, t.window_name,
    t.started_at, t.window_start, t.window_end, t.params_json,
    t.sharpe, t.sortino, t.calmar, t.cagr, t.max_drawdown, t.annual_turnover,
    t.deflated_sharpe, t.pbo, t.trades, t.n_trials, t.reasons, t.record_hash, t.data_mode
from {{ ref('stg_research_ledger__backtest_trials') }} t
left join {{ ref('stg_strategy_library__strategy_registry') }} s using (strategy_id)
