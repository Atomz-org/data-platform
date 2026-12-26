"""Live-NSE-BSE snapshots (IndianAPI via MCP): parsing, landing and the shared metric rules.

The fixture (`nse_bse_snapshot` in conftest.py) is shaped like IndianAPI's payloads;
every figure in it is made up.
"""

from __future__ import annotations

import json
import re

import duckdb
import pytest
from trading_india.sources import nse_bse


@pytest.fixture
def stock(nse_bse_snapshot):
    def _get(symbol: str) -> dict:
        metrics = [m for tool in nse_bse.SUBJECT_DIRS
                   if (f := nse_bse_snapshot / tool / f"{symbol}.json").exists()
                   for m in nse_bse.walk_metrics(nse_bse.load_result(f))]
        return nse_bse.headline_metrics(metrics)
    return _get


def test_every_saved_form_of_a_result_parses(nse_bse_snapshot):
    for name in ("HDFCBANK", "ICICIBANK", "INFY"):             # text, plain JSON, content blocks
        assert nse_bse.load_result(nse_bse_snapshot / "stock" / f"{name}.json")["companyName"]
    assert "trending_stocks" in nse_bse.load_result(nse_bse_snapshot / "trending.json")


def test_an_error_result_is_refused(tmp_path):
    p = tmp_path / "x.json"
    p.write_text("Error executing get_stock_data: API request failed: 401 {\"detail\": \"bad key\"}")
    with pytest.raises(ValueError, match="Error executing"):
        nse_bse.load_result(p)


def test_headline_metrics_prefer_ttm_and_never_use_peers(stock):
    h = stock("HDFCBANK")
    assert h["pe_ratio"] == 20.0                               # TTM, not the fiscal-year 99.9
    assert "TTM" in h["matched"]["pe_ratio"]
    assert h["dividend_yield"] == pytest.approx(0.012)         # percent → fraction
    assert h["roe"] == pytest.approx(0.16) and h["pb_ratio"] == 2.9 and h["eps"] == 85.0
    assert h["market_cap"] == 100000.5                         # Indian digit grouping
    assert h["last_price"] == 1700.0 and h["year_high"] == 2000.0
    assert h["target_price"] == 1955.0                         # from target_price/HDFCBANK.json
    assert h["company_name"] == "HDFC Bank" and h["industry"] == "Regional Banks"
    assert all("peer" not in k.lower() for k in h["matched"].values())


def test_a_missing_ratio_stays_missing(stock):
    h = stock("TCS")
    assert "pe_ratio" not in h                                 # peers' 99.0 is never borrowed
    assert h["dividend_yield"] == pytest.approx(0.017)


def test_industry_maps_to_desk_sectors():
    assert nse_bse.desk_sector("Regional Banks") == "Financials"
    assert nse_bse.desk_sector("Software & Programming") == "Information Technology"
    assert nse_bse.desk_sector("IT Services & Consulting") == "Information Technology"
    assert nse_bse.desk_sector("Renewable Energy Equipment & Services") == "Industrials"
    assert nse_bse.desk_sector("Oil & Gas Refining and Marketing") == "Energy"
    assert nse_bse.desk_sector("Something New") is None


def test_market_lists_resolve_names_and_tickers(nse_bse_snapshot):
    rows = list(nse_bse.nse_bse_market_movers())
    by_list = {(r["tool"], r["list_name"]) for r in rows}
    assert ("trending", "trending_stocks.top_losers") in by_list
    assert ("price_shockers", "NSE_PriceShocker") in by_list
    shock = next(r for r in rows if r["tool"] == "price_shockers")
    assert nse_bse.ticker(shock["ticker"]) == "WAAREEENER"     # .NS suffix removed
    active = next(r for r in rows if r["tool"] == "nse_most_active")
    assert active["ticker"] is None and nse_bse.company_key(active["company_name"]) == "hdfcbank"
    assert len({r["mover_id"] for r in rows}) == len(rows)
    assert all(json.loads(r["raw_item"]) for r in rows)


def test_resources_land_metrics_news_and_every_document(nse_bse_snapshot):
    metrics = list(nse_bse.nse_bse_stock_metrics())
    assert len({r["metric_id"] for r in metrics}) == len(metrics)
    assert {r["tool"] for r in metrics} == {"stock", "target_price"}
    assert not any(re.search("(?i)news", r["section"]) for r in metrics)
    news = list(nse_bse.nse_bse_news())
    assert {r["tradingsymbol"] for r in news} == {"HDFCBANK", "INFY", "WAAREEENER"}
    docs = {r["document_id"].split("|", 1)[1] for r in nse_bse.nse_bse_documents()}
    assert {"commodities.json", "stock/TCS.json", "target_price/HDFCBANK.json"} <= docs


def test_the_metric_rules_match_the_same_rows_in_python_and_duckdb(nse_bse_snapshot):
    """dbt applies the seed with DuckDB's RE2, the review with Python's re: they must agree."""
    exclude, rules = nse_bse.metric_rules()
    metrics = list(nse_bse.nse_bse_stock_metrics())
    con = duckdb.connect()
    for rule in [*rules, {"metric": "__exclude__", "pattern": exclude}]:
        pat = rule["pattern"].pattern
        for m in metrics:
            text = nse_bse.match_text(m) if rule["metric"] != "__exclude__" else (m["section"] or "")
            py = bool(rule["pattern"].search(text))
            sql = con.execute("select regexp_matches(?, ?)", [text, pat]).fetchone()[0]
            assert py == sql, (rule["metric"], pat, text)
    for m in metrics[:200]:
        parsed = con.execute("select try_cast(trim(replace(replace(?, ',', ''), '%', '')) as double)",
                             [m["value_text"]]).fetchone()[0]
        assert parsed == nse_bse.number(m["value_text"]) or (parsed is None and nse_bse.number(m["value_text"]) is None)


def test_the_source_never_calls_indianapi():
    src = open(nse_bse.__file__, encoding="utf-8").read()
    assert not re.search(r"(?i)requests\.|httpx\.|urllib\.request|ISE_API_KEY\s*=", src)
