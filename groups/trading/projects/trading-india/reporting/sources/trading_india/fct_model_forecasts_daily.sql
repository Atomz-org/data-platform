-- source extract for fct_model_forecasts_daily (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    forecast_id,
    prob_up
from marts.fct_model_forecasts_daily
