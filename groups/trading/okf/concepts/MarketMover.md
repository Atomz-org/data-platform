---
type: Concept
title: MarketMover
description: One instrument's place on one market list (trending gainers or losers,
  52-week highs or lows, most active, price shockers) on one snapshot date.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: mover_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `last_price` | decimal | [unit_price](/roles/unit_price.md) |
| `list_name` | string | [status_enum](/roles/status_enum.md) |
| `mover_id` | string | [natural_key](/roles/natural_key.md) |
| `percent_change` | decimal | [return_fraction](/roles/return_fraction.md) |
| `snapshot_date` | date | [event_time](/roles/event_time.md) |
| `tradingsymbol` | string | [foreign_key](/roles/foreign_key.md) |

# Relations

* [market_mover_of_instrument](/relations/market_mover_of_instrument.md) — MarketMover ranks Instrument
