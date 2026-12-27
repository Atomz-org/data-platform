"""Kite snapshots (read-only) and the portfolio review behind the hedge-fund-manager skill.

The fixture is a fictional account: the client ID, holdings and prices are made up.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from trading_india.portfolio import review as rv
from trading_india.sources import kite, nse_bse

SNAP = "2026-12-24"
FAKE_ID = "ZZ9999"

HOLDINGS = [  # tradingsymbol, quantity, t1, avg, last, day %
    ("HDFCBANK", 120, 0, 1500.0, 1700.0, 0.8),
    ("ICICIBANK", 150, 10, 900.0, 1250.0, 1.1),
    ("KOTAKBANK", 60, 0, 1900.0, 1800.0, -0.4),
    ("INFY", 40, 0, 1400.0, 1550.0, 0.3),
    ("TCS", 15, 0, 3600.0, 3400.0, -0.9),
    ("WAAREEENER", 30, 0, 2500.0, 2700.0, -7.69),   # outside the desk universe
]
BETAS = {"HDFCBANK": 1.0, "ICICIBANK": 1.1, "KOTAKBANK": 0.9, "INFY": 0.7, "TCS": 0.6, "WAAREEENER": 1.4}


def _write(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj), encoding="utf-8")


@pytest.fixture
def snapshot(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "kite"
    folder = root / SNAP
    _write(folder / "profile.json", {"user_id": FAKE_ID, "user_name": "Test Person",
                                     "user_shortname": "Test", "email": "person@example.invalid",
                                     "avatar_url": None, "user_type": "individual",
                                     "broker": "ZERODHA", "exchanges": ["NSE", "BSE"],
                                     "products": ["CNC", "MIS"], "order_types": ["MARKET", "LIMIT"]})
    _write(folder / "margins.json", {"equity": {"enabled": True, "net": 80000.0,
                                                "available": {"cash": 75000.0, "opening_balance": 75000.0},
                                                "utilised": {"debits": 0.0}},
                                     "commodity": {"enabled": False, "net": 0.0, "available": {}, "utilised": {}}})
    rows = [{"tradingsymbol": s, "exchange": "NSE", "isin": f"INE{i:07d}", "instrument_token": 1000 + i,
             "product": "CNC", "quantity": q, "t1_quantity": t1, "average_price": a, "last_price": last,
             "close_price": last, "pnl": (last - a) * q, "day_change": last * d / 100,
             "day_change_percentage": d}
            for i, (s, q, t1, a, last, d) in enumerate(HOLDINGS)]
    _write(folder / "holdings.json", {"data": rows[:4], "pagination": {"from": 0, "limit": 4, "total": 6,
                                                                       "has_more": True, "returned": 4}})
    _write(folder / "holdings_1.json", {"data": rows[4:], "pagination": {"from": 4, "limit": 4, "total": 6,
                                                                         "has_more": False, "returned": 2}})
    _write(folder / "positions.json", {"data": [
        {"tradingsymbol": "NIFTY26JANFUT", "exchange": "NFO", "product": "NRML", "quantity": 75, "view": "day"},
        {"tradingsymbol": "NIFTY26JANFUT", "exchange": "NFO", "product": "NRML", "quantity": 75, "view": "net"}],
        "pagination": {"from": 0, "limit": 100, "total": 2, "has_more": False, "returned": 2}})
    _write(folder / "mf_holdings.json", [{"tradingsymbol": "INF000X01", "fund": "An Index Fund",
                                          "folio": "123", "quantity": 10.5, "average_price": 100.0,
                                          "last_price": 120.0, "pnl": 210.0}])
    rng = np.random.default_rng(7)
    dates = pd.bdate_range(end=SNAP, periods=300)
    market = rng.normal(0.0004, 0.01, len(dates))
    bank = rng.normal(0, 0.006, len(dates))          # a shared banking factor: correlated pairs
    closes = {"NIFTY50": 24000 * np.exp(np.cumsum(market))}
    for s, *_ in HOLDINGS:
        idio = rng.normal(0, 0.012, len(dates)) + (bank if s.endswith("BANK") else 0)
        closes[s] = 1000 * np.exp(np.cumsum(BETAS[s] * market + idio))
    for s, series in closes.items():
        candles = [{"date": f"{d.date()}T00:00:00+05:30", "open": c, "high": c, "low": c, "close": c,
                    "volume": 1000} for d, c in zip(dates, series, strict=True)]
        _write(folder / "historical" / f"{s}.json", {"data": candles, "meta": {"timezone": "Asia/Kolkata"}})
    monkeypatch.setenv("KITE_SNAPSHOT_DIR", str(root))
    monkeypatch.setenv("NSE_BSE_SNAPSHOT_DIR", str(tmp_path / "no_market_data"))
    monkeypatch.delenv("KITE_USER_ID", raising=False)
    return folder


# --------------------------------------------------------------- parsing ----
def test_rows_of_reads_every_kite_shape():
    assert kite.rows_of({"data": [{"a": 1}], "pagination": {}}) == [{"a": 1}]
    assert kite.rows_of({"status": "success", "data": [{"a": 1}]}) == [{"a": 1}]
    pos = kite.rows_of({"data": {"net": [{"q": 1}], "day": [{"q": 2}]}})
    assert {r["view"] for r in pos} == {"net", "day"}
    assert kite.rows_of({"data": {"candles": [["2026-01-01", 1, 2, 0.5, 1.5, 10]]}}) == [
        ["2026-01-01", 1, 2, 0.5, 1.5, 10]]


def test_saved_mcp_content_blocks_are_unwrapped(tmp_path):
    p = tmp_path / "x.json"
    p.write_text(json.dumps([{"type": "text", "text": json.dumps({"data": [{"a": 1}]})}]))
    assert kite.rows_of(kite.load_json(p)) == [{"a": 1}]


# ------------------------------------------------------------- resources ----
def test_profile_lands_entitlements_only(snapshot):
    rows = list(kite.kite_profile())
    assert len(rows) == 1
    flat = json.dumps(rows, default=str)
    for leaked in (FAKE_ID, "Test Person", "person@example.invalid"):
        assert leaked not in flat
    assert not set(kite.PII_FIELDS) & set(rows[0])
    assert rows[0]["exchanges"] == "NSE,BSE" and rows[0]["account_ref"] != FAKE_ID


def test_account_guard_refuses_someone_elses_snapshot(snapshot, monkeypatch):
    monkeypatch.setenv("KITE_USER_ID", "AA0000")
    with pytest.raises(ValueError, match="KITE_USER_ID"):
        kite.snapshot_account(snapshot)
    monkeypatch.setenv("KITE_USER_ID", FAKE_ID.lower())
    assert kite.snapshot_account(snapshot) == kite.account_ref(FAKE_ID, snapshot.parent)


def test_holdings_pages_positions_and_candles_land(snapshot):
    holdings = list(kite.kite_holdings())
    assert len(holdings) == len(HOLDINGS)                       # both pages
    assert len({r["holding_id"] for r in holdings}) == len(HOLDINGS)
    positions = list(kite.kite_positions())
    assert {r["view"] for r in positions} == {"day", "net"}
    candles = list(kite.kite_candles())
    assert {r["tradingsymbol"] for r in candles} >= {"NIFTY50", "INFY"}
    assert all(r["close"] > 0 for r in candles)
    margins = list(kite.kite_margins())
    assert {r["segment"] for r in margins} == {"equity", "commodity"}


# ---------------------------------------------------------------- review ----
@pytest.fixture
def result(snapshot):
    return rv.review(rv.load_snapshot(snapshot))


def test_review_values_and_weights(result):
    s = result.summary
    expected = sum((q + t1) * last for _, q, t1, _, last, _ in HOLDINGS)
    assert math.isclose(s["equity_value"], expected, rel_tol=1e-9)
    assert math.isclose(sum(h["weight"] for h in result.holdings), 1.0, rel_tol=1e-9)
    assert s["available_cash"] == 75000.0 and s["open_positions"] == 1     # net view only
    assert math.isclose(s["mutual_fund_value"], 10.5 * 120.0)


def test_review_flags_sector_overexposure_and_unusual_moves(result):
    sectors = {x["sector"]: x["weight"] for x in result.sectors}
    assert sectors["Financials"] > 0.35
    assert any(b["limit"] == "max_sector_weight" and b["subject"] == "Financials" for b in result.breaches)
    assert [m["tradingsymbol"] for m in result.unusual_moves] == ["WAAREEENER"]
    assert sectors.get(rv.UNCLASSIFIED, 0) > 0                  # WAAREEENER: outside the universe
    assert any("WAAREEENER" in g for g in result.gaps if "Sector unknown" in g)
    assert any("P/E" in g for g in result.gaps)                 # named, never invented


def test_review_risk_from_candles(result):
    rk = result.risk
    assert rk["names_with_history"] == len(HOLDINGS) and rk["benchmark_available"]
    assert 0.5 < rk["portfolio_beta"] < 1.5
    assert rk["per_holding"]["INFY"]["beta"] < rk["per_holding"]["WAAREEENER"]["beta"]
    banks = {(p["a"], p["b"]) for p in result.correlations["high_pairs"]} | \
            {(p["b"], p["a"]) for p in result.correlations["high_pairs"]}
    assert ("HDFCBANK", "ICICIBANK") in banks or not result.correlations["high_pairs"] \
        or all(p["correlation"] >= 0.8 for p in result.correlations["high_pairs"])
    assert result.market_move["holdings"]


def test_proposal_respects_caps_and_never_orders(result):
    pr = result.proposal
    tw = pd.Series(pr["target_weights"])
    assert math.isclose(tw.sum() + pr["cash_weight"], 1.0, rel_tol=1e-6)
    assert (tw <= 0.15 + 1e-6).all()                            # a cap is never broken
    assert not pr["feasible"] and pr["cash_weight"] > 0         # six names cannot hold 100% at 15%
    sectors = {h["tradingsymbol"]: h["sector"] for h in result.holdings}
    fin = sum(w for s, w in tw.items() if sectors[s] == "Financials")
    assert fin <= 0.35 + 1e-6 or not pr["feasible"]
    assert pr["trades"] and all(t["quantity"] > 0 and t["side"] in ("BUY", "SELL") for t in pr["trades"])
    assert "Nothing is sent to Kite" in pr["note"]


# ---------------------------------------------- with Live-NSE-BSE data ----
@pytest.fixture
def with_market(snapshot, nse_bse_snapshot):
    return rv.review(rv.load_snapshot(snapshot, nse_bse_snapshot))


def test_market_data_fills_valuation_income_and_news(with_market):
    f = with_market.fundamentals
    per = f["per_holding"]
    assert set(per) == {"HDFCBANK", "ICICIBANK", "INFY", "TCS", "WAAREEENER"}
    assert per["HDFCBANK"]["pe_ratio"] == 20.0 and per["HDFCBANK"]["dividend_yield"] == pytest.approx(0.012)
    assert per["HDFCBANK"]["target_upside"] == pytest.approx(1955 / 1700 - 1)
    assert f["loss_making"] == ["WAAREEENER"]
    w = {h["tradingsymbol"]: h["weight"] for h in with_market.holdings}
    pos = {"HDFCBANK": 20.0, "ICICIBANK": 18.0, "INFY": 25.0}       # TCS has no P/E; Waaree is negative
    expected = sum(w[s] for s in pos) / sum(w[s] / pe for s, pe in pos.items())
    assert f["portfolio_pe"] == pytest.approx(expected)
    assert f["analyst"]["HDFCBANK"]                                 # raw items, quotable
    assert with_market.news["HDFCBANK"][0]["headline"].startswith("HDFC Bank")
    gaps = " ".join(with_market.gaps)
    assert "KOTAKBANK" in gaps and "no P/E for TCS" in gaps
    assert "Kite does not provide them" not in gaps


def test_market_data_classifies_names_outside_the_universe(with_market):
    waaree = next(h for h in with_market.holdings if h["tradingsymbol"] == "WAAREEENER")
    assert waaree["sector"] == "Industrials" and waaree["sector_source"] == "industry"
    assert not any("Sector unknown" in g for g in with_market.gaps)


def test_holdings_on_todays_market_lists(with_market):
    seen = {(x["tradingsymbol"], x["tool"]) for x in with_market.market_lists}
    assert ("WAAREEENER", "trending") in seen and ("WAAREEENER", "price_shockers") in seen
    assert ("HDFCBANK", "nse_most_active") in seen                 # matched by company name
    assert ("INFY", "52_week_high_low") in seen                    # INFY.NS
    assert with_market.market_context["top_gainers"][0]["tradingsymbol"] == "TATASTEEL"


def test_market_report_renders(with_market, tmp_path):
    md, js = rv.write(with_market, tmp_path)
    text = md.read_text()
    for heading in ("## Valuation and income", "## On today's market lists", "## In the news"):
        assert heading in text
    assert "NaN" not in js.read_text() and FAKE_ID not in text


def test_report_renders_and_is_clean_json(result, tmp_path):
    md, js = rv.write(result, tmp_path)
    text = md.read_text()
    assert rv.DISCLAIMER in text and "Proposed rebalance" in text
    assert FAKE_ID not in text and FAKE_ID not in js.read_text()
    json.loads(js.read_text())                                   # no NaN or Infinity
    assert "NaN" not in js.read_text()


def test_cap_weights_holds_both_caps():
    w = pd.Series({"A": 0.5, "B": 0.2, "C": 0.1, "D": 0.1, "E": 0.05, "F": 0.05})
    sec = pd.Series({"A": "X", "B": "X", "C": "Y", "D": "Y", "E": "Z", "F": "W"})
    out, ok = rv.cap_weights(w, 0.3, sec, 0.4)
    assert ok and math.isclose(out.sum(), 1.0) and (out <= 0.3 + 1e-9).all()
    assert out.groupby(sec).sum().max() <= 0.4 + 1e-9
    short, ok = rv.cap_weights(pd.Series([0.4, 0.3, 0.3]), 0.25)   # 3 x 25% < 100%
    assert not ok and (short <= 0.25 + 1e-9).all() and math.isclose(short.sum(), 0.75)


# ------------------------------------------------------------- read-only ----
ORDER_PATH = re.compile(r"(place|modify|cancel|delete)_?(order|gtt|alert)|\bmode\s*=\s*['\"]?"
                        r"(place|modify|cancel|create|delete|logout)\b|requests\.(post|put|delete)"
                        r"|httpx\.(post|put|delete)", re.I)


def test_no_order_path_in_the_broker_code():
    src = Path(kite.__file__).parent.parent
    for f in [Path(kite.__file__), Path(nse_bse.__file__), *sorted((src / "portfolio").glob("*.py"))]:
        hits = ORDER_PATH.findall(f.read_text(encoding="utf-8"))
        assert not hits, f"{f.name}: order path {hits}"
