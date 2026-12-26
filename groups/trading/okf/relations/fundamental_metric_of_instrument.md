---
type: Relation
title: fundamental_metric_of_instrument
description: Optional — only companies in the desk's universe resolve to an Instrument;
  the rest keep their trading symbol.
okf_x_tier: group
okf_x_domain: FundamentalMetric
okf_x_range: Instrument
okf_x_cardinality: MANY_TO_ONE
okf_x_inverse: is reported by
---

# Reading it

* FundamentalMetric reports on Instrument
* Reverse: Instrument is reported by FundamentalMetric

# Between

* Domain: [FundamentalMetric](/concepts/FundamentalMetric.md)
* Range: [Instrument](/concepts/Instrument.md)
