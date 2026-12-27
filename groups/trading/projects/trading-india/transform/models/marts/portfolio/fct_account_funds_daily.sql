select funds_id, account_ref, snapshot_date, segment, enabled, net, available_cash,
       opening_balance, live_balance, collateral, utilised_debits
from {{ ref('stg_kite__margins') }}
