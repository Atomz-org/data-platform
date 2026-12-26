"""Shared fixtures: a small deterministic synthetic market, built without dbt."""

from __future__ import annotations

from datetime import date

import pytest
from trading_india import catalog
from trading_india.science import panel as panel_mod
from trading_india.sources import synthetic

N_INSTRUMENTS = 8
END = date(2019, 12, 31)


@pytest.fixture(scope="session")
def instruments() -> list[tuple[str, str]]:
    return [(i.instrument_id, i.sector) for i in catalog.universe()][:N_INSTRUMENTS]


@pytest.fixture(scope="session")
def market(instruments):
    return synthetic.simulate(instruments, end=END)


@pytest.fixture(scope="session")
def panel(market, instruments):
    return panel_mod.from_frames(market.bars, market.index_bars, dict(instruments))


@pytest.fixture()
def research_dir(tmp_path, monkeypatch):
    """Ledger, hold-out and cards in a temp dir, never the committed record."""
    monkeypatch.setenv("TST_RESEARCH_DIR", str(tmp_path / "research"))
    return tmp_path / "research"


# ------------------------------------------------ Live-NSE-BSE snapshot ----
# Shaped like IndianAPI's payloads as the Live-NSE-BSE MCP returns them; every
# company figure, headline and URL is made up.
NSE_BSE_DATE = "2026-12-24"


def _stock(name: str, industry: str, price: str, metrics: dict[str, list[tuple[str, str, str]]],
           news: list[tuple[str, str]]) -> dict:
    return {
        "companyName": name, "industry": industry,
        "companyProfile": {"companyDescription": f"{name} is a fictional test company.",
                           "peerCompanyList": [{"companyName": "A Peer", "priceToEarningsValueRatio": 99.0,
                                                "dividendYieldIndicatedAnnualDividend": 9.0}]},
        "currentPrice": {"BSE": price, "NSE": price},
        "percentChange": "0.40", "yearHigh": "2,000.00", "yearLow": "1,000.00",
        "keyMetrics": {sec: [{"displayName": d, "key": k, "value": v} for d, k, v in rows]
                       for sec, rows in metrics.items()},
        "financials": [{"FiscalYear": "2025", "stockFinancialMap": {"INC": [
            {"displayName": "EPS", "key": "DilutedEPSExcludingExtraOrdItems", "value": "1.0"}]}}],
        "analystView": [{"ratingName": "Buy", "numberOfAnalystsLatest": "20"}],
        "recentNews": [{"headline": h, "date": d, "url": f"https://news.example.invalid/{i}"}
                       for i, (h, d) in enumerate(news)],
    }


def _metrics(pe_ttm: str | None, pb: str, dy: str, roe: str, eps: str) -> dict:
    valuation = [("P/E excluding extraordinary items - most recent fiscal year",
                  "pPerEExcludingExtraordinaryItemsMostRecentFiscalYear", "99.9")]
    if pe_ttm is not None:
        valuation.append(("P/E basic excluding extraordinary items - TTM",
                          "pPerEBasicExcludingExtraordinaryItemsTTM", pe_ttm))
    else:                       # no P/E at all for this company
        valuation = []
    valuation += [("Price to book - most recent quarter", "priceToBookMostRecentQuarter", pb),
                  ("Dividend yield - indicated annual dividend / current price",
                   "currentDividendYieldCommonStockPrimaryIssueLTM", dy),
                  ("Market capitalization", "marketCap", "1,00,000.5")]
    return {"valuation": valuation,
            "mgmtEffectiveness": [("Return on average equity - trailing 12 month",
                                   "returnOnAverageEquityTrailing12Month", roe)],
            "persharedata": [("EPS basic excluding extraordinary items - TTM",
                              "ePSBasicExcludingExtraordinaryItemsTTM", eps)],
            "financialstrength": [("Total debt/total equity", "totalDebtPerTotalEquityMostRecentQuarter",
                                   "12.0")]}


def _write_json(p, obj, form: str = "json") -> None:
    import json as _json
    p.parent.mkdir(parents=True, exist_ok=True)
    body = _json.dumps(obj, indent=2)
    if form == "text":                       # the server's own text form
        body = f"Result:\n\n{body}"
    elif form == "blocks":                   # an MCP content-block list
        body = _json.dumps([{"type": "text", "text": f"Stock Data:\n\n{body}"}])
    p.write_text(body, encoding="utf-8")


@pytest.fixture
def nse_bse_snapshot(tmp_path, monkeypatch):
    root = tmp_path / "nse_bse"
    folder = root / NSE_BSE_DATE
    stocks = {
        "HDFCBANK": (_stock("HDFC Bank", "Regional Banks", "1,700.00", _metrics("20.0", "2.9", "1.20", "16.0", "85.0"),
                            [("HDFC Bank's loan growth slows in a fictional quarter", "2026-12-23")]), "text"),
        "ICICIBANK": (_stock("ICICI Bank", "Regional Banks", "1,250.00", _metrics("18.0", "3.1", "0.80", "17.5", "69.4"),
                             []), "json"),
        "INFY": (_stock("Infosys", "Software & Programming", "1,550.00", _metrics("25.0", "7.5", "2.50", "29.0", "62.0"),
                        [("Infosys signs a fictional deal", "2026-12-22")]), "blocks"),
        "TCS": (_stock("Tata Consultancy Services", "IT Services & Consulting", "3,400.00",
                       _metrics(None, "12.0", "1.70", "45.0", "130.0"), []), "json"),
        "WAAREEENER": (_stock("Waaree Energies", "Renewable Energy Equipment & Services", "2,700.00",
                              _metrics("-30.0", "9.0", "0.10", "-4.0", "-90.0"),
                              [("Waaree Energies falls in a fictional sell-off", "2026-12-24")]), "json"),
    }
    for sym, (payload, form) in stocks.items():
        _write_json(folder / "stock" / f"{sym}.json", payload, form)
    _write_json(folder / "target_price" / "HDFCBANK.json",
                {"priceTarget": {"Mean": "1,955.00", "High": "2,200.00", "Low": "1,600.00",
                                 "NumberOfEstimates": "30"}})
    _write_json(folder / "trending.json", {"trending_stocks": {
        "top_gainers": [{"ticker_id": "TATASTEEL", "company_name": "Tata Steel", "price": "150.20",
                         "percent_change": "3.10", "volume": "1,234,567"}],
        "top_losers": [{"ticker_id": "WAAREEENER", "company_name": "Waaree Energies", "price": "2700.00",
                        "percent_change": "-7.69", "volume": "987,654"}]}}, "text")
    _write_json(folder / "price_shockers.json", {"NSE_PriceShocker": [
        {"tickerId": "WAAREEENER.NS", "companyName": "Waaree Energies", "price": "2700",
         "percentChange": "-7.69"}], "BSE_PriceShocker": []})
    _write_json(folder / "nse_most_active.json", [
        {"company": "HDFC Bank Ltd.", "price": "1700.00", "percent_change": "0.80", "volume": "9,876,543"}])
    _write_json(folder / "52_week_high_low.json", {"NSE_52WeekHighLow": {
        "high52Week": [{"ticker": "INFY.NS", "company": "Infosys", "price": "1550", "52_week_high": "1555"}],
        "low52Week": []}})
    _write_json(folder / "commodities.json", [{"commoditySymbol": "GOLD", "lastTradedPrice": "77000"}])
    monkeypatch.setenv("NSE_BSE_SNAPSHOT_DIR", str(root))
    return folder
