select index_bar_id, index_code, trade_date, data_mode,
       open_level, high_level, low_level, close_level, ret_1d, log_ret_1d, ret_63d, ma_200_gap
from {{ ref('int_index__daily') }}
