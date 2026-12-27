---
type: Concept
title: CompanyFundamentals
description: One company's headline valuation and income numbers on one snapshot date,
  picked from its FundamentalMetrics by seeds/fundamental_metric_map.csv.
okf_x_tier: group
okf_x_parent: Event
okf_x_abstract: false
okf_x_identity: fundamentals_id
---

# Properties

| Property | Datatype | Role |
|---|---|---|
| `dividend_yield` | decimal | [rate_fraction](/roles/rate_fraction.md) |
| `eps` | decimal | [unit_price](/roles/unit_price.md) |
| `fundamentals_id` | string | [natural_key](/roles/natural_key.md) |
| `industry` | string | [status_enum](/roles/status_enum.md) |
| `market_cap` | decimal | [money_amount](/roles/money_amount.md) |
| `pb_ratio` | decimal | [ratio_statistic](/roles/ratio_statistic.md) |
| `pe_ratio` | decimal | [ratio_statistic](/roles/ratio_statistic.md) |
| `roe` | decimal | [rate_fraction](/roles/rate_fraction.md) |
| `snapshot_date` | date | [event_time](/roles/event_time.md) |
| `tradingsymbol` | string | [foreign_key](/roles/foreign_key.md) |

# Relations

* [company_fundamentals_of_instrument](/relations/company_fundamentals_of_instrument.md) — CompanyFundamentals values Instrument
