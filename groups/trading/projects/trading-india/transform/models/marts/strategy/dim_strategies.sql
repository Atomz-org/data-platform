-- Implemented strategies joined to the published card each implements, with the
-- latest research outcome per strategy from the ledger.
with latest as (
    select strategy_id, max(revision) as revision
    from {{ ref('stg_research_ledger__backtest_trials') }}
    group by 1
),
final_stage as (
    select t.strategy_id,
           max(case when t.stage = 'V6' then t.verdict end) as holdout_verdict,
           max(t.stage) filter (where t.verdict = 'fail')    as failed_stage,
           count(*)                                          as trials
    from {{ ref('stg_research_ledger__backtest_trials') }} t
    join latest l using (strategy_id, revision)
    group by 1
)
select
    r.strategy_id, r.family, r.title, r.hypothesis, r.rationale, r.reference,
    r.card_id, c.title as card_title, c.asset_class as card_asset_class,
    r.rebalance, r.requires_fno, r.revision, r.features,
    coalesce(case when f.holdout_verdict = 'pass' then 'validated'
                  when f.failed_stage is not null then 'retired' end, 'not_run') as research_status,
    f.failed_stage,
    coalesce(f.trials, 0) as trials
from {{ ref('stg_strategy_library__strategy_registry') }} r
left join {{ ref('stg_strategy_library__strategy_cards') }} c using (card_id)
left join final_stage f using (strategy_id)
