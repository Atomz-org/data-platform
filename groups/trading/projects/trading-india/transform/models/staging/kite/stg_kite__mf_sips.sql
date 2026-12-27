-- SIPs per account per snapshot date (ADR-0015). instalments = -1 means open-ended.
with src as (
    {{ optional_source('kite', 'kite_mf_sips', {
        'account_ref': 'varchar', 'snapshot_date': 'date', 'sip_id': 'varchar',
        'tradingsymbol': 'varchar', 'fund': 'varchar', 'status': 'varchar', 'frequency': 'varchar',
        'transaction_type': 'varchar', 'instalment_amount': 'double', 'instalments': 'double',
        'completed_instalments': 'double', 'pending_instalments': 'double',
        'next_instalment': 'date'}) }}
)
select
    cast(snapshot_date as varchar) || '|' || account_ref || '|' || sip_id as sip_key, account_ref, sip_id,
    snapshot_date, tradingsymbol as isin, fund, upper(status) as status, lower(frequency) as frequency,
    round(instalment_amount, 2) as instalment_amount,
    case when instalments < 0 then null else cast(instalments as bigint) end as instalments,
    cast(completed_instalments as bigint) as completed_instalments,
    cast(pending_instalments as bigint) as pending_instalments, next_instalment
from src
