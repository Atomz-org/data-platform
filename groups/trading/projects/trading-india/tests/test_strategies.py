"""Every registered strategy: produces weights, trades, and cannot see the future."""

import numpy as np
import pandas as pd
import pytest
from trading_india.backtest import costs, engine
from trading_india.strategies.library import REGISTRY

FAST = sorted(s for s, spec in REGISTRY.items() if spec.family != "machine_learning")


def test_registry_entries_are_complete():
    for sid, s in REGISTRY.items():
        assert s.strategy_id == sid
        assert s.hypothesis and s.rationale and s.reference
        assert s.rebalance in ("D", "W", "M")
        assert set(s.param_grid) <= set(s.params), f"{sid}: every swept parameter needs a default"
        assert s.features, f"{sid} declares no features (knowledge-graph reads edges)"


@pytest.mark.parametrize("sid", FAST)
def test_strategy_trades(sid, panel):
    s = REGISTRY[sid]
    w = s.target_weights(panel)
    assert w.shape[1] == panel.close.shape[1]
    r = engine.run(w, panel.open, panel.close, costs.load("futures" if s.requires_fno else "delivery"),
                   long_only=not s.requires_fno)
    assert r.trades > 0
    assert np.isfinite(r.returns).all()
    if not s.requires_fno:
        assert (w.fillna(0) >= -1e-12).all().all(), "a cash strategy emitted a short"


@pytest.mark.parametrize("sid", FAST)
def test_no_lookahead(sid, panel):
    """Weights up to T must not change when every session after T is removed.

    The comparison stops a month before the cut: a month-end rebalance is placed from
    the published trading calendar, not from data, and the truncated panel cannot know
    the calendar continues.
    """
    s = REGISTRY[sid]
    cut = panel.dates[750]
    full = s.target_weights(panel).fillna(0.0)
    part = s.target_weights(panel.slice(end=cut)).fillna(0.0)
    common = part.index[part.index <= cut - pd.Timedelta(days=35)]
    pd.testing.assert_frame_equal(full.loc[common], part.loc[common], check_exact=False, atol=1e-9)
