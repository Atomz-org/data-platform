---
type: Table
title: fct_feature_store_daily
description: 'The ML feature store: one row per instrument per session.'
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: PriceBar
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_feature_store_daily
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `atr_14_pct` | DECIMAL | ratio_statistic | A dimensionless statistic (Sharpe, volatility, turnover, RSI). Never summed; compared, ranked or averaged with care. | 1.00 |
| `bb_z_20` | DECIMAL | ratio_statistic | A dimensionless statistic (Sharpe, volatility, turnover, RSI). Never summed; compared, ranked or averaged with care. | 1.00 |
| `beta_60` | DECIMAL | ratio_statistic | A dimensionless statistic (Sharpe, volatility, turnover, RSI). Never summed; compared, ranked or averaged with care. | 1.00 |
| `dist_52w_high` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `feature_id` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |
| `instrument_id` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_instruments](/tables/dim_instruments.md) | 1.00 |
| `ma_200_gap` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `ma_50_gap` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `mom_12_1` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `parkinson_vol_21` | DECIMAL | ratio_statistic | A dimensionless statistic (Sharpe, volatility, turnover, RSI). Never summed; compared, ranked or averaged with care. | 1.00 |
| `ppo_12_26` | DECIMAL | ratio_statistic | A dimensionless statistic (Sharpe, volatility, turnover, RSI). Never summed; compared, ranked or averaged with care. | 1.00 |
| `rel_strength_63` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `ret_126d` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `ret_1d` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `ret_21d` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `ret_252d` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `ret_5d` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `ret_63d` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `rsi_14` | DECIMAL | ratio_statistic | A dimensionless statistic (Sharpe, volatility, turnover, RSI). Never summed; compared, ranked or averaged with care. | 1.00 |
| `trade_date` | TIMESTAMP | event_time | When the event occurred. Candidate agg time dimension. | 1.00 |
| `vol_21` | DECIMAL | ratio_statistic | A dimensionless statistic (Sharpe, volatility, turnover, RSI). Never summed; compared, ranked or averaged with care. | 1.00 |
| `vol_63` | DECIMAL | ratio_statistic | A dimensionless statistic (Sharpe, volatility, turnover, RSI). Never summed; compared, ranked or averaged with care. | 1.00 |
| `volume_z_21` | DECIMAL | ratio_statistic | A dimensionless statistic (Sharpe, volatility, turnover, RSI). Never summed; compared, ranked or averaged with care. | 1.00 |
| `xs_rank_mom_12_1` | DECIMAL | probability | A probability in [0, 1] (classifier output, deflated Sharpe, PBO). Tested with `between 0 and 1`. | 1.00 |
| `xs_rank_vol_63` | DECIMAL | probability | A probability in [0, 1] (classifier output, deflated Sharpe, PBO). Tested with `between 0 and 1`. | 1.00 |

# Concept

Instantiates [PriceBar](/concepts/PriceBar.md).

# Lineage

* **Upstream:** [fct_daily_bars](/tables/fct_daily_bars.md), `int_features__market_relative`, `int_features__technical`
* **Read by:** `research_loop` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
* **Decision** ADR-0001 — dlt lands raw only; dbt owns staging, adjustment and grain (accepted · 2026-12)
