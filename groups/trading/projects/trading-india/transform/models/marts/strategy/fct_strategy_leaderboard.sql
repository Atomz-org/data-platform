-- One row per strategy revision: development, selection-bias and hold-out numbers.
select
    strategy_id || '@' || cast(revision as varchar)      as strategy_revision_id,
    strategy_id, family, revision,
    max(case when stage = 'V3' then sharpe end)          as dev_sharpe,
    max(case when stage = 'V5' then deflated_sharpe end) as deflated_sharpe,
    max(case when stage = 'V5' then pbo end)             as pbo,
    max(case when stage = 'V5' then n_trials end)        as trials_counted,
    max(case when stage = 'V6' then sharpe end)          as holdout_sharpe,
    max(case when stage = 'V6' then max_drawdown end)    as holdout_max_drawdown,
    max(case when stage = 'V6' then cagr end)            as holdout_cagr,
    case when max(case when stage = 'V6' then verdict end) = 'pass' then 'validated'
         when count(*) filter (where verdict = 'fail') > 0 then 'retired'
         else 'in_progress' end                           as outcome,
    min(stage) filter (where verdict = 'fail')           as failed_stage,
    max(started_at)                                       as last_trial_at,
    max(data_mode)                                        as data_mode
from {{ ref('fct_backtest_trials') }}
where stage <> 'V2sweep'
group by strategy_id, family, revision
