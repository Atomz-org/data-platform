"""Daily NSE bars and index levels, landed raw by dlt.

Two modes, one contract. `TST_DATA_MODE=synthetic` (the default, and what CI
runs) lands the deterministic market in `sources/synthetic.py`;
`TST_DATA_MODE=yahoo` lands Yahoo Finance's free daily chart series for the
`.NS` symbols in the `instruments` seed, the same public data the vendored
india-day-trader-skill reads. Both write identical columns, and every row says
which mode produced it (`data_mode`), so a synthetic number can never pass as a
market fact downstream.

dlt lands raw only: no returns, no adjustments, no joins (ADR-0002). dbt owns
staging and everything after it.

    TST_DATA_MODE=yahoo uv run tst run trading-india --stage ingest
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import dlt

from trading_india import catalog
from trading_india._compat import annotate
from trading_india.sources import synthetic

YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
# A plain browser User-Agent: Yahoo refuses the default python one. Generic on
# purpose — nothing that identifies the operator.
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; trading-science-tree/0.1)"}
HISTORY_YEARS = 11
OVERLAP_DAYS = 10

BAR_COLUMNS = {
    "bar_id": {"data_type": "text", "nullable": False},
    "instrument_id": {"data_type": "text", "nullable": False},
    "trade_date": {"data_type": "date", "nullable": False},
    "open": {"data_type": "double"},
    "high": {"data_type": "double"},
    "low": {"data_type": "double"},
    "close": {"data_type": "double"},
    "adj_close": {"data_type": "double"},
    "volume": {"data_type": "bigint"},
    "currency": {"data_type": "text"},
    "exchange_code": {"data_type": "text"},
    "data_mode": {"data_type": "text", "nullable": False},
}

INDEX_COLUMNS = {
    "index_bar_id": {"data_type": "text", "nullable": False},
    "index_code": {"data_type": "text", "nullable": False},
    "trade_date": {"data_type": "date", "nullable": False},
    "open": {"data_type": "double"},
    "high": {"data_type": "double"},
    "low": {"data_type": "double"},
    "close": {"data_type": "double"},
    "data_mode": {"data_type": "text", "nullable": False},
}


# --------------------------------------------------------------- yahoo -----
def _yahoo_series(symbol: str, since: date) -> list[dict[str, Any]]:
    """One symbol's daily candles from `since`, as plain dicts. Empty on no data."""
    from dlt.sources.helpers import requests

    period1 = int(datetime(since.year, since.month, since.day, tzinfo=UTC).timestamp())
    period2 = int(time.time())
    resp = requests.get(YAHOO_CHART.format(symbol=symbol), headers=HEADERS, params={
        "period1": period1, "period2": period2, "interval": "1d",
        "events": "div,splits", "includeAdjustedClose": "true"})
    resp.raise_for_status()
    result = (resp.json().get("chart") or {}).get("result") or []
    if not result:
        return []
    res = result[0]
    offset = int(res.get("meta", {}).get("gmtoffset") or 19800)  # IST = +05:30
    quote = (res.get("indicators", {}).get("quote") or [{}])[0]
    adj = ((res.get("indicators", {}).get("adjclose") or [{}])[0]).get("adjclose") or []
    rows = []
    for i, ts in enumerate(res.get("timestamp") or []):
        close = (quote.get("close") or [None])[i] if quote.get("close") else None
        if close is None:
            continue  # a halted or partial session: Yahoo sends nulls
        day = datetime.fromtimestamp(ts + offset, tz=UTC).date()
        rows.append({
            "trade_date": day,
            "open": quote["open"][i], "high": quote["high"][i], "low": quote["low"][i],
            "close": close, "adj_close": adj[i] if i < len(adj) else close,
            "volume": (quote.get("volume") or [None])[i],
            "currency": res.get("meta", {}).get("currency", "INR"),
        })
    return rows


def _since(state: dict[str, Any], key: str) -> date:
    last = state.get(key)
    if last:
        return date.fromisoformat(last) - timedelta(days=OVERLAP_DAYS)
    return date.today() - timedelta(days=365 * HISTORY_YEARS)


# ------------------------------------------------------------ resources ----
@dlt.resource(name="daily_bars", write_disposition="merge", primary_key="bar_id",
              columns=BAR_COLUMNS)
@annotate(
    source="market_data",
    concept="PriceBar",
    grain="one instrument per NSE session",
    description="Daily OHLCV candles per NSE equity, in rupees as quoted; adj_close is "
                "the source's split/dividend-adjusted close. Unadjusted, unconverted.",
    roles={
        "bar_id": "natural_key",
        "instrument_id": "foreign_key",
        "trade_date": "event_time",
        "open": "unit_price",
        "high": "unit_price",
        "low": "unit_price",
        "close": "unit_price",
        "adj_close": "unit_price",
        "volume": "quantity",
        "currency": "currency_code",
        "exchange_code": "foreign_key",
        "data_mode": "status_enum",
    },
    rename={"open": "open_price", "high": "high_price", "low": "low_price",
            "close": "close_price", "adj_close": "adj_close_price",
            "currency": "currency_code"},
    links={"instrument_id": "Instrument", "exchange_code": "Exchange"},
)
def daily_bars() -> Iterator[dict[str, Any]]:
    mode = catalog.data_mode()
    universe = catalog.universe()
    if mode == "synthetic":
        mkt = synthetic.simulate([(i.instrument_id, i.sector) for i in universe])
        for row in mkt.bars.to_dict("records"):
            yield {**row, "bar_id": f"{row['instrument_id']}|{row['trade_date']}",
                   "currency": "INR", "exchange_code": "NSE", "data_mode": "synthetic"}
        return
    state = dlt.current.resource_state().setdefault("last_trade_date", {})
    for ins in universe:
        rows = _yahoo_series(ins.yahoo_symbol, _since(state, ins.instrument_id))
        for r in rows:
            yield {**r, "bar_id": f"{ins.instrument_id}|{r['trade_date']}",
                   "instrument_id": ins.instrument_id, "exchange_code": ins.exchange_code,
                   "data_mode": "yahoo"}
        if rows:
            state[ins.instrument_id] = max(r["trade_date"] for r in rows).isoformat()


@dlt.resource(name="index_bars", write_disposition="merge", primary_key="index_bar_id",
              columns=INDEX_COLUMNS)
@annotate(
    source="market_data",
    concept="IndexLevel",
    grain="one index per NSE session",
    description="Daily OHLC levels for NIFTY 50, NIFTY BANK and India VIX. VIX is an "
                "annualised implied-volatility percentage, not a price.",
    roles={
        "index_bar_id": "natural_key",
        "index_code": "foreign_key",
        "trade_date": "event_time",
        "open": "unit_price",
        "high": "unit_price",
        "low": "unit_price",
        "close": "unit_price",
        "data_mode": "status_enum",
    },
    rename={"open": "open_level", "high": "high_level", "low": "low_level",
            "close": "close_level"},
    links={"index_code": "MarketIndex"},
)
def index_bars() -> Iterator[dict[str, Any]]:
    mode = catalog.data_mode()
    if mode == "synthetic":
        mkt = synthetic.simulate([(i.instrument_id, i.sector) for i in catalog.universe()])
        for row in mkt.index_bars.to_dict("records"):
            yield {**row, "index_bar_id": f"{row['index_code']}|{row['trade_date']}",
                   "data_mode": "synthetic"}
        return
    state = dlt.current.resource_state().setdefault("last_trade_date", {})
    for idx in catalog.indices():
        rows = _yahoo_series(idx.yahoo_symbol, _since(state, idx.index_code))
        for r in rows:
            yield {"index_bar_id": f"{idx.index_code}|{r['trade_date']}",
                   "index_code": idx.index_code, "trade_date": r["trade_date"],
                   "open": r["open"], "high": r["high"], "low": r["low"],
                   "close": r["close"], "data_mode": "yahoo"}
        if rows:
            state[idx.index_code] = max(r["trade_date"] for r in rows).isoformat()


@dlt.source(name="market_data")
def market_data_source():
    return daily_bars, index_bars
