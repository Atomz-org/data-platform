---
type: Table
title: fct_stock_fundamentals_daily
description: 'Headline valuation and income numbers per company per snapshot, picked
  from IndianAPI''s payload by seeds/fundamental_metric_map.csv, with the desk sector
  (the universe''s, else IndianAPI''s industry mapped by seeds/industry_sector_map.csv).
  Point-in-time: never used in a backtest. The portfolio review reads it.'
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: PriceBar
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_stock_fundamentals_daily
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `company_name` | VARCHAR | free_text | Unstructured text. Never a dimension. | 1.00 |
| `desk_sector` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |
| `dividend_yield` | DECIMAL | rate_fraction | A proportion stored as a fraction — 0.15 means 15%. Drawdowns are negative fractions. | 1.00 |
| `dividend_yield_key` | VARCHAR | free_text | Unstructured text. Never a dimension. | 1.00 |
| `eps` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `fundamentals_id` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |
| `in_research_universe` | BOOLEAN | flag | A true/false state of the row. Passes through staging; never aggregated. | 1.00 |
| `industry` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |
| `instrument_id` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_instruments](/tables/dim_instruments.md) | 1.00 |
| `last_price` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `market_cap` | DECIMAL | money_amount | Monetary value. Requires a sibling currency_code. | 1.00 |
| `pb_ratio` | DECIMAL | ratio_statistic | A dimensionless statistic (Sharpe, volatility, turnover, RSI). Never summed; compared, ranked or averaged with care. | 1.00 |
| `pe_ratio` | DECIMAL | ratio_statistic | A dimensionless statistic (Sharpe, volatility, turnover, RSI). Never summed; compared, ranked or averaged with care. | 1.00 |
| `pe_ratio_key` | VARCHAR | free_text | Unstructured text. Never a dimension. | 1.00 |
| `roe` | DECIMAL | rate_fraction | A proportion stored as a fraction — 0.15 means 15%. Drawdowns are negative fractions. | 1.00 |
| `sector_source` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |
| `snapshot_date` | TIMESTAMP | event_time | When the event occurred. Candidate agg time dimension. | 1.00 |
| `target_price` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `target_upside` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `tradingsymbol` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_instruments](/tables/dim_instruments.md) | 1.00 |
| `year_high` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `year_low` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |

# Concept

Instantiates [PriceBar](/concepts/PriceBar.md).

# Metrics

* [companies_with_fundamentals](/metrics/companies_with_fundamentals.md)
* [mean_dividend_yield](/metrics/mean_dividend_yield.md)
* [median_pe_ratio](/metrics/median_pe_ratio.md)

# Lineage

* **Upstream:** [dim_instruments](/tables/dim_instruments.md), `stg_nse_bse__stock_metrics`
* **Read by:** `report_index` (trading-science-desk), `report_metrics_companies_with_fundamentals` (trading-science-desk), `report_metrics_mean_dividend_yield` (trading-science-desk), `report_metrics_median_pe_ratio` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
