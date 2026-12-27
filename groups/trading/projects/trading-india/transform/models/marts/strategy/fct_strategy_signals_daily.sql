select s.signal_id, s.strategy_id, s.instrument_id, s.signal_date, s.target_weight,
       abs(s.target_weight) as gross_weight, i.sector
from {{ ref('stg_research_ledger__signals') }} s
left join {{ ref('instruments') }} i using (instrument_id)
