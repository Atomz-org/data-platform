---
type: Relation
title: news_item_about_instrument
description: Optional, as for FundamentalMetric.
okf_x_tier: group
okf_x_domain: NewsItem
okf_x_range: Instrument
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: is in the news as
---

# Reading it

* NewsItem is about Instrument
* Reverse: Instrument is in the news as NewsItem

# Between

* Domain: [NewsItem](/concepts/NewsItem.md)
* Range: [Instrument](/concepts/Instrument.md)
