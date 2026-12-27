{{ optional_source('research_ledger', 'backtest_trials', {
    'trial_id': 'varchar', 'strategy_id': 'varchar', 'revision': 'integer', 'stage': 'varchar',
    'verdict': 'varchar', 'window_name': 'varchar', 'params_json': 'varchar',
    'started_at': 'timestamp', 'window_start': 'date', 'window_end': 'date',
    'sharpe': 'double', 'sortino': 'double', 'calmar': 'double', 'cagr': 'double',
    'max_drawdown': 'double', 'annual_turnover': 'double', 'deflated_sharpe': 'double',
    'pbo': 'double', 'trades': 'integer', 'n_trials': 'integer', 'reasons': 'varchar',
    'record_hash': 'varchar', 'data_mode': 'varchar'}) }}
