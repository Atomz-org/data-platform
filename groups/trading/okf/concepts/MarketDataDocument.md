---
type: Concept
title: MarketDataDocument
description: One saved Live-NSE-BSE tool result, verbatim, on one snapshot date.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: document_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `document_id` | string | [natural_key](/roles/natural_key.md) |
| `payload` | string | [free_text](/roles/free_text.md) |
| `snapshot_date` | date | [event_time](/roles/event_time.md) |
| `tool` | string | [status_enum](/roles/status_enum.md) |
