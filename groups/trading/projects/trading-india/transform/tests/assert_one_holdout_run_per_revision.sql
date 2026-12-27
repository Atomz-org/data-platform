-- The hold-out is run once per strategy revision. A second run means it was tuned against.
{{ config(tags=['research']) }}
select strategy_id, revision, count(*) as holdout_runs
from {{ ref('fct_backtest_trials') }}
where stage = 'V6'
group by 1, 2
having count(*) > 1
