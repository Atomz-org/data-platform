---
type: Concept
title: NewsItem
description: One news headline IndianAPI attaches to a company on one snapshot date.
  Headline and link only.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: news_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `headline` | string | [free_text](/roles/free_text.md) |
| `news_id` | string | [natural_key](/roles/natural_key.md) |
| `snapshot_date` | date | [event_time](/roles/event_time.md) |
| `tradingsymbol` | string | [foreign_key](/roles/foreign_key.md) |
| `url` | string | [free_text](/roles/free_text.md) |

# Relations

* [news_item_about_instrument](/relations/news_item_about_instrument.md) — NewsItem is about Instrument
