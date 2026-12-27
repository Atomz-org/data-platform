select
    strategy_id, family, title, hypothesis, rationale, reference,
    nullif(card_id, '')            as card_id,
    rebalance,
    cast(requires_fno as boolean)  as requires_fno,
    cast(revision as integer)      as revision,
    features
from {{ source('strategy_library', 'strategy_registry') }}
