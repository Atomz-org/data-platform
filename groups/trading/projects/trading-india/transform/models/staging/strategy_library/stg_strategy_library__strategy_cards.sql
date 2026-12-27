-- Optional: the cards come from a vendored submodule, which a shallow checkout may
-- not have initialised. Without it this model is empty, never an error.
with cards as (
    {{ optional_source('strategy_library', 'strategy_cards', {
        'card_id': 'varchar', 'asset_class': 'varchar', 'title': 'varchar', 'tagline': 'varchar',
        'level': 'varchar', 'holding_period': 'varchar', 'markets': 'varchar', 'idea': 'varchar',
        'rationale': 'varchar', 'rules': 'varchar', 'data_needed': 'varchar',
        'failure_modes': 'varchar', 'reference': 'varchar', 'source_repo': 'varchar',
        'source_path': 'varchar', 'source_commit': 'varchar'}) }}
)
select
    card_id, asset_class, title, tagline,
    nullif(level, '')           as level,
    nullif(holding_period, '')  as holding_period,
    markets, idea, rationale, rules, data_needed, failure_modes, reference,
    source_repo, source_path, source_commit
from cards
