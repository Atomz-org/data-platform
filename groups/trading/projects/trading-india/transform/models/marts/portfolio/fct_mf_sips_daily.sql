-- The SIP book per snapshot date (read only, ADR-0015). instalment_amount adds across SIPs
-- of one snapshot, never across snapshots.
select sip_key, account_ref, sip_id, snapshot_date, isin, fund, status, frequency,
       instalment_amount, instalments, completed_instalments, pending_instalments,
       next_instalment, status = 'ACTIVE' as is_active
from {{ ref('stg_kite__mf_sips') }}
