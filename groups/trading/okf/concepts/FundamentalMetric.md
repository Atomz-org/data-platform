---
type: Concept
title: FundamentalMetric
description: One value IndianAPI reports for one company on one snapshot date (a key
  metric, a statement line, a price field), with its section path and raw text.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: metric_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `metric_id` | string | [natural_key](/roles/natural_key.md) |
| `metric_key` | string | [status_enum](/roles/status_enum.md) |
| `section` | string | [status_enum](/roles/status_enum.md) |
| `snapshot_date` | date | [event_time](/roles/event_time.md) |
| `tradingsymbol` | string | [foreign_key](/roles/foreign_key.md) |
| `value_text` | string | [free_text](/roles/free_text.md) |

# Relations

* [fundamental_metric_of_instrument](/relations/fundamental_metric_of_instrument.md) — FundamentalMetric reports on Instrument
