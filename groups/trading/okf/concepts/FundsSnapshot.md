---
type: Concept
title: FundsSnapshot
description: Available and utilised funds for one account segment (equity, commodity)
  on one snapshot date.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: funds_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `account_ref` | string | [foreign_key](/roles/foreign_key.md) |
| `available_cash` | decimal | [money_amount](/roles/money_amount.md) |
| `funds_id` | string | [natural_key](/roles/natural_key.md) |
| `net` | decimal | [money_amount](/roles/money_amount.md) |
| `segment` | string | [status_enum](/roles/status_enum.md) |
| `snapshot_date` | date | [event_time](/roles/event_time.md) |

# Relations

* [funds_snapshot_of_broker_account](/relations/funds_snapshot_of_broker_account.md) — FundsSnapshot funds BrokerAccount
