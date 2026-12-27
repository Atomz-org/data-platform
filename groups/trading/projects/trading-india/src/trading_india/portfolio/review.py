"""The portfolio review: the numbers behind the hedge-fund-manager skill.

An AI "hedge fund manager" is only as honest as its arithmetic, so the
arithmetic lives here: deterministic, tested, the same for every agent. The
agent reads Kite (read-only MCP), saves the snapshot, runs this, and narrates
the result. It never computes a weight or a beta in its head, and it never
places an order.

    uv run tst portfolio review                 # latest snapshot under data/kite/
    uv run tst portfolio review --warehouse     # from the portfolio marts instead

What it reports, all from the user's own Kite data:

* value, cost, unrealised and day P&L, cash, mutual funds;
* allocation by holding and sector, concentration (HHI, effective names);
* winners, laggards and unusual day moves;
* risk from Kite daily candles: volatility, beta to NIFTY 50, drawdown, 1M/3M
  against the benchmark, correlated and anti-correlated pairs, and how today's
  index move should have moved each holding against how it did move;
* breaches of `config/portfolio_policy.yaml`;
* a rebalance *proposal* (inverse-volatility or HRP within the caps, net of
  NSE costs) for a human to review, never sent anywhere;
* with a Live-NSE-BSE snapshot (IndianAPI, ADR-0011): P/E, P/B, dividend yield,
  ROE and analyst targets per holding, the book's P/E and yield, news headlines,
  which holdings are on today's market lists, and a sector for names outside the
  desk universe;
* the gaps: what neither source provides is named, not invented.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from trading_india import catalog
from trading_india.backtest import costs as cost_mod
from trading_india.science import portfolio as alloc
from trading_india.sources import kite, nse_bse

POLICY_FILE = catalog.CONFIG_DIR / "portfolio_policy.yaml"
REPORT_DIR = catalog.DATA_DIR / "reports" / "portfolio"
TRADING_DAYS = 252
UNCLASSIFIED = "Unclassified"
DISCLAIMER = ("Read-only review of your own Kite data. Nothing here is an order, and nothing "
              "was sent to Kite. Not investment advice: past prices do not predict returns.")


def load_policy(path: Path = POLICY_FILE) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ book ----
@dataclass
class Book:
    """One account at one snapshot: holdings, cash, prices."""
    snapshot_date: date
    account_ref: str
    holdings: pd.DataFrame          # index tradingsymbol
    closes: pd.DataFrame            # index trade_date, one column per symbol (+ benchmark)
    cash: float | None = None
    mf_value: float | None = None
    open_positions: int = 0
    source: str = ""
    market: MarketData | None = None


@dataclass
class MarketData:
    """One Live-NSE-BSE snapshot, reduced to what the review uses."""
    as_of: date
    source: str
    fundamentals: dict[str, dict[str, Any]]      # symbol -> headline metrics (+ matched keys)
    analyst: dict[str, list[dict[str, Any]]]     # symbol -> raw analyst / recommendation items
    news: dict[str, list[dict[str, Any]]]        # symbol -> headlines
    movers: list[dict[str, Any]]                 # every market-list row, numbers parsed


HOLDING_COLS = ["exchange", "quantity", "average_price", "last_price", "day_change_fraction"]


def _sectors() -> dict[str, str]:
    return {i.instrument_id: i.sector for i in catalog.universe()}


def frame_holdings(rows: list[dict[str, Any]]) -> pd.DataFrame:
    """Kite holding rows -> one row per symbol with value, cost, P&L, weight and sector."""
    recs = []
    for r in rows:
        q = (kite._num(r.get("quantity")) or 0.0) + (kite._num(r.get("t1_quantity")) or 0.0)
        if q <= 0 or not r.get("tradingsymbol"):
            continue
        pct = kite._num(r.get("day_change_percentage"))
        recs.append({"tradingsymbol": str(r["tradingsymbol"]).upper(),
                     "exchange": str(r.get("exchange") or "").upper(), "quantity": q,
                     "average_price": kite._num(r.get("average_price")) or 0.0,
                     "last_price": kite._num(r.get("last_price")) or 0.0,
                     "day_change_fraction": (pct / 100.0) if pct is not None else np.nan})
    if not recs:
        return pd.DataFrame(columns=[*HOLDING_COLS, "market_value", "cost_value", "unrealised_pnl",
                                     "return_on_cost", "weight", "sector", "in_research_universe"]
                            ).rename_axis("tradingsymbol")
    df = pd.DataFrame(recs)
    df["cost_value"] = df["quantity"] * df["average_price"]
    g = df.groupby("tradingsymbol").agg(exchange=("exchange", "first"), quantity=("quantity", "sum"),
                                        cost_value=("cost_value", "sum"),
                                        last_price=("last_price", "max"),
                                        day_change_fraction=("day_change_fraction", "first"))
    g["average_price"] = g["cost_value"] / g["quantity"]
    g["market_value"] = g["quantity"] * g["last_price"]
    g["unrealised_pnl"] = g["market_value"] - g["cost_value"]
    g["return_on_cost"] = np.where(g["cost_value"] > 0, g["market_value"] / g["cost_value"] - 1, np.nan)
    total = g["market_value"].sum()
    g["weight"] = g["market_value"] / total if total > 0 else 0.0
    sectors = _sectors()
    g["sector"] = [sectors.get(s, UNCLASSIFIED) for s in g.index]
    g["in_research_universe"] = [s in sectors for s in g.index]
    return g.sort_values("market_value", ascending=False)


def _closes_from_folder(folder: Path) -> pd.DataFrame:
    series = {}
    for f in sorted((folder / "historical").glob("*.json")):
        pts = {}
        for r in kite.rows_of(kite.load_json(f)):
            if isinstance(r, list) and len(r) >= 5:
                r = dict(zip(("date", "open", "high", "low", "close", "volume"), r, strict=False))
            d = kite._candle_date(r.get("date")) if isinstance(r, dict) else None
            c = kite._num(r.get("close")) if isinstance(r, dict) else None
            if d and c and c > 0:
                pts[pd.Timestamp(d)] = c
        if pts:
            series[f.stem.upper()] = pd.Series(pts)
    return pd.DataFrame(series).sort_index() if series else pd.DataFrame()


def latest_snapshot(root: Path | None = None) -> Path | None:
    dirs = kite.snapshot_dirs(root)
    return dirs[-1][1] if dirs else None


def load_snapshot(folder: Path, market: Path | None = None) -> Book:
    """A Book straight from a snapshot folder of saved Kite MCP results.

    The Live-NSE-BSE snapshot taken on or before the same date is attached when one
    exists (`market` overrides the folder)."""
    acct = kite.snapshot_account(folder)
    rows = [r for f in kite._files(folder, "holdings") for r in kite.rows_of(kite.load_json(f))
            if isinstance(r, dict)]
    cash = None
    if (folder / "margins.json").exists():
        m = kite.load_json(folder / "margins.json")
        m = m.get("data", m) if isinstance(m, dict) else {}
        cash = kite._num(((m.get("equity") or {}).get("available") or {}).get("cash"))
    mf = [r for f in kite._files(folder, "mf_holdings") for r in kite.rows_of(kite.load_json(f))
          if isinstance(r, dict)]
    mf_value = sum((kite._num(r.get("quantity")) or 0) * (kite._num(r.get("last_price")) or 0)
                   for r in mf) if mf else None
    pos = [r for f in kite._files(folder, "positions") for r in kite.rows_of(kite.load_json(f))
           if isinstance(r, dict) and r.get("view", "net") == "net" and kite._num(r.get("quantity"))]
    book = Book(date.fromisoformat(folder.name), acct, frame_holdings(rows),
                _closes_from_folder(folder), cash, mf_value, len(pos), f"snapshot {folder.name}")
    return attach_market(book, market)


def load_warehouse(db: Path | None = None, snapshot_date: date | None = None) -> Book:
    """A Book from the portfolio marts (after `tst portfolio land`)."""
    import duckdb

    con = duckdb.connect(str(db or catalog.warehouse_path()), read_only=True)
    try:
        latest = con.execute("select account_ref, max(snapshot_date) from marts.fct_portfolio_holdings_daily "
                             + ("where snapshot_date <= ? " if snapshot_date else "")
                             + "group by 1 order by 2 desc limit 1",
                             [snapshot_date] if snapshot_date else []).fetchone()
        if not latest:
            raise LookupError("no holdings in marts.fct_portfolio_holdings_daily; run `tst portfolio land`")
        acct, d = latest
        rows = con.execute("select tradingsymbol, exchange_code as exchange, quantity, average_price, "
                           "last_price, day_change_fraction * 100 as day_change_percentage "
                           "from marts.fct_portfolio_holdings_daily where account_ref = ? "
                           "and snapshot_date = ?", [acct, d]).fetchdf().to_dict("records")
        cash = con.execute("select available_cash from marts.fct_account_funds_daily where account_ref = ? "
                           "and snapshot_date = ? and segment = 'equity'", [acct, d]).fetchone()
        closes = con.execute("select trade_date, tradingsymbol, close_price "
                             "from marts.fct_broker_prices_daily where trade_date <= ?", [d]).fetchdf()
        mf = con.execute("select sum(units * last_price) from staging.stg_kite__mf_holdings "
                         "where account_ref = ? and snapshot_date = ?", [acct, d]).fetchone()
        npos = con.execute("select count(*) from marts.fct_portfolio_positions_daily where "
                           "account_ref = ? and snapshot_date = ?", [acct, d]).fetchone()
        market = load_market_warehouse(con, d)
    finally:
        con.close()
    wide = (closes.pivot(index="trade_date", columns="tradingsymbol", values="close_price")
            .sort_index() if not closes.empty else pd.DataFrame())
    wide.index = pd.to_datetime(wide.index)
    return Book(d, acct, frame_holdings(rows), wide, cash[0] if cash else None,
                mf[0] if mf and mf[0] is not None else None, int(npos[0]) if npos else 0,
                "warehouse", market)


ANALYST_SECTION = re.compile(r"(?i)analyst|reco|target")


def _mover(r: dict[str, Any], tool: str) -> dict[str, Any]:
    pc = nse_bse.number(r.get("percent_change"))
    return {"tool": tool, "list_name": r.get("list_name"), "rank": r.get("rank"),
            "tradingsymbol": nse_bse.ticker(r.get("ticker")), "company_name": r.get("company_name"),
            "last_price": nse_bse.number(r.get("price")),
            "percent_change": pc / 100.0 if pc is not None else None}


def load_market_folder(folder: Path) -> MarketData:
    """A Live-NSE-BSE snapshot folder (data/nse_bse/<date>/) as the review needs it."""
    fundamentals, analyst, news = {}, {}, {}
    payloads: dict[str, dict[str, Any]] = {}
    for tool, symbol, f in nse_bse._subject_files(folder):
        obj = nse_bse._safe(f)
        if obj is not None:
            payloads.setdefault(symbol, {})[tool] = obj
    for symbol, by_tool in payloads.items():
        metrics = [m for tool in nse_bse.SUBJECT_DIRS if tool in by_tool
                   for m in nse_bse.walk_metrics(by_tool[tool])]
        fundamentals[symbol] = _with_derived(nse_bse.headline_metrics(metrics))
        analyst[symbol] = [m for m in metrics if ANALYST_SECTION.search(m["section"] or "")][:12]
        news[symbol] = list(nse_bse.news_items(by_tool["stock"]))[:5] if "stock" in by_tool else []
    movers = []
    for stem in nse_bse.MOVER_FILES:
        f = folder / f"{stem}.json"
        obj = nse_bse._safe(f) if f.exists() else None
        movers += [_mover(r, stem) for r in (nse_bse.mover_rows(obj) if obj is not None else ())]
    return MarketData(date.fromisoformat(folder.name), f"IndianAPI snapshot {folder.name}",
                      fundamentals, analyst, news, movers)


def _with_derived(f: dict[str, Any]) -> dict[str, Any]:
    tp, lp = f.get("target_price"), f.get("last_price")
    f["target_upside"] = (tp / lp - 1) if tp and lp and tp > 0 and lp > 0 else None
    f["desk_sector"] = nse_bse.desk_sector(f.get("industry"))
    return f


def load_market_warehouse(con, d: date) -> MarketData | None:
    """The latest market snapshot on or before `d` from the live-market marts."""
    import duckdb

    try:
        as_of = con.execute("select max(snapshot_date) from marts.fct_stock_fundamentals_daily "
                            "where snapshot_date <= ?", [d]).fetchone()[0]
        mv_as_of = con.execute("select max(snapshot_date) from marts.fct_market_movers_daily "
                               "where snapshot_date <= ?", [d]).fetchone()[0]
        as_of = max(x for x in (as_of, mv_as_of) if x) if (as_of or mv_as_of) else None
        if as_of is None:
            return None
        cols = ("tradingsymbol", "company_name", "industry", "desk_sector", "pe_ratio", "pb_ratio",
                "dividend_yield", "roe", "eps", "market_cap", "last_price", "year_high", "year_low",
                "target_price", "target_upside", "pe_ratio_key", "dividend_yield_key")
        rows = con.execute(f"select {', '.join(cols)} from marts.fct_stock_fundamentals_daily "
                           "where snapshot_date = ?", [as_of]).fetchall()
        fundamentals = {}
        for r in rows:
            rec = dict(zip(cols, r, strict=True))
            sym = rec.pop("tradingsymbol")
            matched = {k: v for k, v in (("pe_ratio", rec.pop("pe_ratio_key")),
                                         ("dividend_yield", rec.pop("dividend_yield_key"))) if v}
            fundamentals[sym] = {**{k: v for k, v in rec.items() if v is not None}, "matched": matched,
                                 "desk_sector": nse_bse.desk_sector(rec.get("industry"))}
        analyst: dict[str, list[dict[str, Any]]] = {}
        for sym, sec, key, disp, val in con.execute(
                "select tradingsymbol, section, metric_key, display_name, value_text "
                "from staging.stg_nse_bse__stock_metrics where snapshot_date = ? "
                "and regexp_matches(section, '(?i)analyst|reco|target') order by tool, seq",
                [as_of]).fetchall():
            if len(analyst.setdefault(sym, [])) < 12:
                analyst[sym].append({"section": sec, "metric_key": key, "display_name": disp,
                                     "value_text": val})
        news: dict[str, list[dict[str, Any]]] = {}
        for sym, h, pub, url, src in con.execute(
                "select tradingsymbol, headline, published, url, news_source from marts.fct_stock_news "
                "where snapshot_date = ? order by tradingsymbol, news_id", [as_of]).fetchall():
            if len(news.setdefault(sym, [])) < 5:
                news[sym].append({"headline": h, "published": pub, "url": url, "source": src})
        movers = [{"tool": t, "list_name": ln, "rank": rk, "tradingsymbol": sym, "company_name": cn,
                   "last_price": lp, "percent_change": pc}
                  for t, ln, rk, sym, cn, lp, pc in con.execute(
                      "select tool, list_name, rank, tradingsymbol, company_name, last_price, "
                      "percent_change from marts.fct_market_movers_daily where snapshot_date = ? "
                      "order by tool, list_name, rank", [as_of]).fetchall()]
    except duckdb.CatalogException:
        return None
    return MarketData(as_of, f"IndianAPI warehouse {as_of}", fundamentals, analyst, news, movers)


def attach_market(book: Book, folder: Path | None = None) -> Book:
    """Attach the Live-NSE-BSE snapshot taken on or before the book's date, if there is one."""
    folder = folder or nse_bse.snapshot_on_or_before(book.snapshot_date)
    if folder is not None:
        book.market = load_market_folder(folder)
    return book


# ---------------------------------------------------------------- review ----
@dataclass
class Review:
    snapshot_date: str
    account_ref: str
    source: str
    policy_as_of: str
    summary: dict[str, Any]
    holdings: list[dict[str, Any]]
    sectors: list[dict[str, Any]]
    concentration: dict[str, Any]
    performers: dict[str, list[dict[str, Any]]]
    unusual_moves: list[dict[str, Any]]
    risk: dict[str, Any]
    correlations: dict[str, Any]
    market_move: dict[str, Any]
    breaches: list[dict[str, Any]]
    proposal: dict[str, Any]
    fundamentals: dict[str, Any] = field(default_factory=dict)
    news: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    market_lists: list[dict[str, Any]] = field(default_factory=list)
    market_context: dict[str, Any] = field(default_factory=dict)
    gaps: list[str] = field(default_factory=list)
    disclaimer: str = DISCLAIMER

    def to_json(self) -> str:
        return json.dumps(_clean(asdict(self)), indent=2, sort_keys=False)

    def to_markdown(self) -> str:
        return render_markdown(self)


def _clean(x: Any) -> Any:
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if not math.isfinite(float(x)) else round(float(x), 6)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, (date, pd.Timestamp)):
        return x.isoformat()[:10]
    return x


def log_returns(closes: pd.DataFrame, max_abs: float) -> pd.DataFrame:
    """Daily log returns; one-day moves beyond `max_abs` (splits, bonuses) are dropped."""
    if closes.empty:
        return closes
    r = np.log(closes.where(closes > 0)).diff()
    return r.mask(r.abs() > max_abs)


def cap_weights(w: pd.Series, single_cap: float, sectors: pd.Series | None = None,
                sector_cap: float | None = None, iters: int = 200) -> tuple[pd.Series, bool]:
    """Weights with each name <= single_cap and each sector <= sector_cap.

    Excess is redistributed pro rata to names with room. When no name has room
    (six names cannot hold 100% under a 15% cap), the excess is left unallocated:
    the weights then sum to less than w.sum(), the rest is cash, and `feasible` is
    False. A cap is never broken to stay fully invested. `Unclassified` is not a
    sector and is never capped as one.
    """
    w = w.astype(float).copy()
    total = float(w.sum())
    for _ in range(iters):
        changed = False
        over = w > single_cap + 1e-12
        if over.any():
            excess = float((w[over] - single_cap).sum())
            w[over] = single_cap
            changed = True
            room = (~over) & (w < single_cap)
            if room.any() and w[room].sum() > 0:
                w[room] += excess * w[room] / w[room].sum()
        if sectors is not None and sector_cap is not None:
            sw = w.groupby(sectors).sum()
            for sec, val in sw.items():
                if sec == UNCLASSIFIED or val <= sector_cap + 1e-12:
                    continue
                names = sectors[sectors == sec].index
                excess = float(val - sector_cap)
                w[names] *= sector_cap / val
                others = (sectors != sec) & (w < single_cap)
                others &= ~sectors.isin([s for s, v in w.groupby(sectors).sum().items()
                                         if s != UNCLASSIFIED and v >= sector_cap - 1e-12])
                if others.any() and w[others].sum() > 0:
                    w[others] += excess * w[others] / w[others].sum()
                changed = True
        if not changed:
            break
    feasible = bool(abs(w.sum() - total) <= 1e-9)
    return w, feasible


def _pct_move(r: pd.Series, n: int) -> float:
    tail = r.dropna().iloc[-n:]
    return float(np.expm1(tail.sum())) if len(tail) >= max(5, n // 2) else float("nan")


def _drawdown(r: pd.Series) -> float:
    eq = np.exp(r.fillna(0).cumsum())
    return float((eq / eq.cummax() - 1).min()) if len(eq) else float("nan")


def review(book: Book, policy: dict[str, Any] | None = None) -> Review:
    pol = policy or load_policy()
    lim, sig, rk, prop = pol["limits"], pol["signals"], pol["risk"], pol["proposal"]
    h = _with_market_sectors(book.holdings, book.market)
    mkt = book.market
    bench = rk.get("benchmark", "NIFTY50")
    equity = float(h["market_value"].sum()) if not h.empty else 0.0
    cost = float(h["cost_value"].sum()) if not h.empty else 0.0
    day_pnl = float((h["market_value"] * h["day_change_fraction"] / (1 + h["day_change_fraction"]))
                    .sum(skipna=True)) if not h.empty else 0.0
    capital = equity + (book.cash or 0.0) + (book.mf_value or 0.0)
    summary = {"equity_value": equity, "cost_value": cost, "unrealised_pnl": equity - cost,
               "return_on_cost": (equity / cost - 1) if cost > 0 else float("nan"),
               "day_pnl": day_pnl, "available_cash": book.cash, "mutual_fund_value": book.mf_value,
               "total_capital": capital, "equity_fraction": equity / capital if capital else float("nan"),
               "holdings": len(h), "open_positions": book.open_positions}

    holdings = [{"tradingsymbol": s, **{k: r[k] for k in ("quantity", "average_price", "last_price",
                                                          "market_value", "unrealised_pnl",
                                                          "return_on_cost", "day_change_fraction",
                                                          "weight", "sector", "sector_source",
                                                          "in_research_universe")}}
                for s, r in h.iterrows()]
    sectors = ([{"sector": s, "weight": float(w), "names": int((h["sector"] == s).sum())}
                for s, w in h.groupby("sector")["weight"].sum().sort_values(ascending=False).items()]
               if not h.empty else [])
    hhi = float((h["weight"] ** 2).sum()) if not h.empty else float("nan")
    concentration = {"hhi": hhi, "effective_names": 1 / hhi if hhi and hhi > 0 else float("nan"),
                     "top5_weight": float(h["weight"].nlargest(5).sum()) if not h.empty else 0.0,
                     "largest": h.index[0] if not h.empty else None,
                     "largest_weight": float(h["weight"].iloc[0]) if not h.empty else 0.0}

    def pick(df: pd.DataFrame, col: str, n: int, asc: bool) -> list[dict[str, Any]]:
        d = df.dropna(subset=[col]).sort_values(col, ascending=asc).head(n)
        return [{"tradingsymbol": s, col: float(r[col]), "unrealised_pnl": float(r["unrealised_pnl"]),
                 "weight": float(r["weight"])} for s, r in d.iterrows()]

    half = max(1, min(5, len(h) // 2))          # winners and laggards never share a name
    performers = {"winners": pick(h, "return_on_cost", half, False) if not h.empty else [],
                  "laggards": pick(h, "return_on_cost", half, True) if len(h) > 1 else [],
                  "day_up": pick(h, "day_change_fraction", 3, False) if not h.empty else [],
                  "day_down": pick(h, "day_change_fraction", 3, True) if not h.empty else []}
    unusual = ([{"tradingsymbol": s, "day_change_fraction": float(r["day_change_fraction"]),
                 "weight": float(r["weight"])}
                for s, r in h.iterrows()
                if pd.notna(r["day_change_fraction"]) and abs(r["day_change_fraction"]) >= sig["unusual_day_move"]]
               if not h.empty else [])

    # -- risk from Kite candles ----------------------------------------------
    rets = log_returns(book.closes, rk["max_abs_log_return"]).iloc[-rk["lookback_sessions"]:]
    held = [s for s in h.index if s in rets.columns and rets[s].count() >= 60]
    b = rets[bench] if bench in rets.columns else None
    risk: dict[str, Any] = {"lookback_sessions": int(len(rets)), "covered_weight": float(h.loc[held, "weight"].sum()) if held else 0.0,
                            "names_with_history": len(held), "benchmark": bench,
                            "benchmark_available": b is not None}
    per: dict[str, dict[str, float]] = {}
    for s in held:
        r = rets[s]
        beta = float("nan")
        if b is not None:
            pair = pd.concat([r, b], axis=1).dropna()
            if len(pair) >= 60 and pair.iloc[:, 1].var() > 0:
                beta = float(pair.cov().iloc[0, 1] / pair.iloc[:, 1].var())
        per[s] = {"volatility": float(r.std(ddof=1) * math.sqrt(TRADING_DAYS)), "beta": beta,
                  "return_1m": _pct_move(r, 21), "return_3m": _pct_move(r, 63)}
    corr_out: dict[str, Any] = {"negative_pairs": [], "high_pairs": [], "average_pairwise": float("nan")}
    if held:
        w = h.loc[held, "weight"] / h.loc[held, "weight"].sum()
        port = rets[held].fillna(0.0) @ w
        port_beta = float(np.nansum([w[s] * per[s]["beta"] for s in held])) if b is not None else float("nan")
        risk.update({"portfolio_volatility": float(port.std(ddof=1) * math.sqrt(TRADING_DAYS)),
                     "portfolio_beta": port_beta, "max_drawdown": _drawdown(port),
                     "portfolio_return_1m": _pct_move(port, 21), "portfolio_return_3m": _pct_move(port, 63),
                     "benchmark_return_1m": _pct_move(b, 21) if b is not None else float("nan"),
                     "benchmark_return_3m": _pct_move(b, 63) if b is not None else float("nan"),
                     "per_holding": per,
                     "note": "Current weights held through the window: what this book did, not what "
                             "you earned."})
        if len(held) >= 2:
            c = rets[held].corr(min_periods=60)
            pairs = [(a, z, float(c.loc[a, z])) for i, a in enumerate(held) for z in held[i + 1:]
                     if pd.notna(c.loc[a, z])]
            corr_out = {"negative_pairs": [{"a": a, "b": z, "correlation": v} for a, z, v in pairs
                                           if v <= sig["negative_correlation"]],
                        "high_pairs": [{"a": a, "b": z, "correlation": v} for a, z, v in pairs
                                       if v >= sig["high_correlation"]],
                        "average_pairwise": float(np.mean([v for *_, v in pairs])) if pairs else float("nan")}

    # -- how today's index move should have moved each holding ---------------
    market: dict[str, Any] = {"benchmark_day_return": float("nan"), "as_of": None, "holdings": []}
    if b is not None and b.dropna().size:
        market["benchmark_day_return"] = float(np.expm1(b.dropna().iloc[-1]))
        market["as_of"] = b.dropna().index[-1]
        for s in held:
            act = h.loc[s, "day_change_fraction"]
            if pd.isna(act) or pd.isna(per[s]["beta"]):
                continue
            exp_ = per[s]["beta"] * market["benchmark_day_return"]
            market["holdings"].append({"tradingsymbol": s, "beta": per[s]["beta"], "expected": exp_,
                                       "actual": float(act), "residual": float(act - exp_),
                                       "flag": bool(abs(act - exp_) >= sig["beta_residual"])})

    # -- policy -------------------------------------------------------------
    breaches = []
    for s, r in h.iterrows():
        if r["weight"] > lim["max_single_weight"]:
            breaches.append({"limit": "max_single_weight", "subject": s, "value": float(r["weight"]),
                             "cap": lim["max_single_weight"]})
    for sec in sectors:
        if sec["sector"] != UNCLASSIFIED and sec["weight"] > lim["max_sector_weight"]:
            breaches.append({"limit": "max_sector_weight", "subject": sec["sector"],
                             "value": sec["weight"], "cap": lim["max_sector_weight"]})
    if risk.get("portfolio_volatility", 0) > lim["target_volatility"]:
        breaches.append({"limit": "target_volatility", "subject": "portfolio",
                         "value": risk["portfolio_volatility"], "cap": lim["target_volatility"]})
    if 0 < len(h) < lim["min_holdings"]:
        breaches.append({"limit": "min_holdings", "subject": "portfolio", "value": len(h),
                         "cap": lim["min_holdings"]})

    proposal = _proposal(h, rets, held, per, equity, lim, prop)

    fundamentals, news, lists, context = _market_sections(h, mkt)
    gaps = []
    if mkt is None:
        gaps += ["P/E, dividend yield and other fundamentals: Kite does not provide them. Connect the "
                 "optional `live-nse-bse` MCP (IndianAPI) and save `get_stock_data` for each holding "
                 "to include them.", "News and corporate announcements are not in Kite's MCP; the "
                 "`live-nse-bse` snapshot carries IndianAPI's headlines."]
    else:
        if mkt.as_of < book.snapshot_date:
            gaps.append(f"Market data is from {mkt.as_of}, older than the Kite snapshot "
                        f"({book.snapshot_date}).")
        no_f = [s for s in h.index if s not in mkt.fundamentals]
        if no_f:
            gaps.append(f"No IndianAPI fundamentals saved for {', '.join(no_f)}: save `get_stock_data` "
                        "as stock/<SYMBOL>.json to include them.")
        no_pe = [s for s in h.index if s in mkt.fundamentals and mkt.fundamentals[s].get("pe_ratio") is None]
        if no_pe:
            gaps.append(f"IndianAPI's payload had no P/E for {', '.join(no_pe)}.")
        if not any(news.values()):
            gaps.append("No news headlines in the saved IndianAPI payloads.")
        if not mkt.movers:
            gaps.append("No market lists saved (trending, 52-week, most active, price shockers).")
    missing = [s for s in h.index if s not in held]
    if missing:
        gaps.append(f"No usable daily history for {', '.join(missing)}: save `market` mode=historical "
                    "(interval=day, one year) for them to include them in the risk numbers and proposal.")
    unclassified = h.index[h["sector"] == UNCLASSIFIED].tolist() if not h.empty else []
    if unclassified:
        gaps.append(f"Sector unknown for {', '.join(unclassified)} (outside the desk universe); sector "
                    "limits ignore them.")
    if b is None:
        gaps.append(f"No {bench} history saved: beta and benchmark comparison are unavailable.")
    if book.open_positions:
        gaps.append(f"{book.open_positions} open position(s) (intraday or F&O) are not part of the proposal.")

    return Review(book.snapshot_date.isoformat(), book.account_ref, book.source, str(pol.get("as_of")),
                  summary, holdings, sectors, concentration, performers, unusual, risk, corr_out,
                  market, breaches, proposal, fundamentals, news, lists, context, gaps)


def _with_market_sectors(h: pd.DataFrame, mkt: MarketData | None) -> pd.DataFrame:
    """The desk universe's sector, else IndianAPI's industry mapped to a desk sector."""
    h = h.copy()
    h["sector_source"] = np.where(h["in_research_universe"].astype(bool), "desk", "none") if len(h) else []
    if mkt is None or h.empty:
        return h
    for s in h.index[h["sector"] == UNCLASSIFIED]:
        sec = (mkt.fundamentals.get(s) or {}).get("desk_sector")
        if sec:
            h.loc[s, ["sector", "sector_source"]] = [sec, "industry"]
    return h


def _on_lists(h: pd.DataFrame, mkt: MarketData) -> list[dict[str, Any]]:
    names = {nse_bse.company_key((mkt.fundamentals.get(s) or {}).get("company_name")): s
             for s in h.index if (mkt.fundamentals.get(s) or {}).get("company_name")}
    names.update({nse_bse.company_key(i.instrument_name): i.instrument_id
                  for i in catalog.instruments() if i.instrument_id in h.index})
    names.pop("", None)
    out = []
    for m in mkt.movers:
        sym = m["tradingsymbol"] if m["tradingsymbol"] in h.index else names.get(
            nse_bse.company_key(m["company_name"]))
        if sym:
            out.append({"tradingsymbol": sym, "tool": m["tool"], "list_name": m["list_name"],
                        "rank": m["rank"], "percent_change": m["percent_change"],
                        "weight": float(h.loc[sym, "weight"])})
    return out


def _market_sections(h: pd.DataFrame, mkt: MarketData | None):
    if mkt is None or h.empty:
        return {}, {}, [], {}
    per = {s: {k: v for k, v in (mkt.fundamentals.get(s) or {}).items()} for s in h.index
           if s in mkt.fundamentals}
    w = h["weight"]
    pe = pd.Series({s: f.get("pe_ratio") for s, f in per.items()}, dtype=float)
    dy = pd.Series({s: f.get("dividend_yield") for s, f in per.items()}, dtype=float)
    pos = pe[pe > 0].index
    port_pe = float(w[pos].sum() / (w[pos] / pe[pos]).sum()) if len(pos) else float("nan")
    cov_dy = dy.dropna().index
    port_dy = float((w[cov_dy] * dy[cov_dy]).sum() / w[cov_dy].sum()) if len(cov_dy) else float("nan")
    fundamentals = {
        "as_of": mkt.as_of, "source": mkt.source,
        "covered_weight": float(w[list(per)].sum()) if per else 0.0,
        "portfolio_pe": port_pe, "pe_covered_weight": float(w[pos].sum()) if len(pos) else 0.0,
        "portfolio_dividend_yield": port_dy,
        "dividend_covered_weight": float(w[cov_dy].sum()) if len(cov_dy) else 0.0,
        "loss_making": [s for s in pe.index if pd.notna(pe[s]) and pe[s] <= 0],
        "per_holding": per,
        "analyst": {s: mkt.analyst[s] for s in h.index if mkt.analyst.get(s)},
        "note": "As IndianAPI reports them on the as-of date. P/E is the weighted harmonic mean over "
                "names with positive earnings; dividend yield the weighted mean over names that "
                "report one. `matched` names the key each number came from.",
    }
    news = {s: mkt.news[s] for s in h.index if mkt.news.get(s)}
    gl = [m for m in mkt.movers if m["tool"] == "trending"]
    context = {"top_gainers": [m for m in gl if re.search(r"(?i)gain", m["list_name"] or "")][:5],
               "top_losers": [m for m in gl if re.search(r"(?i)los", m["list_name"] or "")][:5],
               "lists_saved": sorted({m["tool"] for m in mkt.movers})}
    return fundamentals, news, _on_lists(h, mkt), context


def _proposal(h: pd.DataFrame, rets: pd.DataFrame, held: list[str], per: dict, equity: float,
              lim: dict, prop: dict) -> dict[str, Any]:
    out: dict[str, Any] = {"method": prop["weighting"], "trades": [], "feasible": True,
                           "note": "A proposal for you to review. Nothing is sent to Kite; you place "
                                   "any order yourself."}
    if len(held) < 2 or equity <= 0:
        out["note"] = "Not enough holdings with daily history for a proposal (need 2)."
        return out
    current = h["weight"]
    managed = current[held].sum()
    if prop["weighting"] == "hrp":
        raw = alloc.hrp(rets[held])
    elif prop["weighting"] == "equal":
        raw = pd.Series(1.0 / len(held), index=held)
    else:
        raw = alloc.inverse_vol(rets[held])
    target = current.copy()
    target[held] = raw.reindex(held).fillna(0.0) * managed
    target, feasible = cap_weights(target, lim["max_single_weight"], h["sector"], lim["max_sector_weight"])
    cm = cost_mod.load(prop.get("cost_product", "delivery"))
    trades, turnover, est_cost = [], 0.0, 0.0
    for s in h.index:
        dw = float(target[s] - current[s])
        if abs(dw) <= prop["rebalance_threshold"]:
            continue
        px = float(h.loc[s, "last_price"])
        qty = int(round(dw * equity / px)) if px > 0 else 0
        if qty == 0:
            continue
        value = abs(qty) * px
        side = "BUY" if qty > 0 else "SELL"
        c = value * ((cm.buy_rate if side == "BUY" else cm.sell_rate) + cm.slippage) \
            + (cm.dp_charge_inr if side == "SELL" else 0.0)
        trades.append({"tradingsymbol": s, "side": side, "quantity": abs(qty), "price": px,
                       "value": value, "weight_now": float(current[s]), "weight_target": float(target[s]),
                       "estimated_cost": c})
        turnover += value
        est_cost += c
    w_new = target[held]                       # unallocated weight is cash: no volatility, no beta
    port_new = rets[held].fillna(0.0) @ w_new
    out.update({"feasible": feasible, "trades": trades,
                "cash_weight": max(0.0, 1.0 - float(target.sum())),
                "turnover_fraction": turnover / 2 / equity, "estimated_cost": est_cost,
                "volatility_after": float(port_new.std(ddof=1) * math.sqrt(TRADING_DAYS)),
                "beta_after": float(np.nansum([w_new[s] * per[s]["beta"] for s in held])),
                "target_weights": {s: float(target[s]) for s in h.index}})
    if not feasible:
        out["note"] += (f" The caps cannot all be met with {len(h)} names, so "
                        f"{out['cash_weight']:.0%} is left as cash; more names would keep it invested.")
    return out


# ------------------------------------------------------------- rendering ----
def _inr(x: Any) -> str:
    return "—" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"₹{x:,.0f}"


def _pc(x: Any, signed: bool = False) -> str:
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    return f"{x:+.1%}" if signed else f"{x:.1%}"


def _num(x: Any, nd: int = 2) -> str:
    return "—" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:.{nd}f}"


def render_markdown(rv: Review) -> str:
    s, c, rk = rv.summary, rv.concentration, rv.risk
    L = [f"# Portfolio review — {rv.snapshot_date}", "",
         f"> {rv.disclaimer}", "",
         f"<sub>Source: {rv.source} · account `{rv.account_ref}` · policy {rv.policy_as_of}</sub>", "",
         "## Summary", "",
         "| equity value | cost | unrealised P&L | return on cost | day P&L | cash | mutual funds |",
         "|---:|---:|---:|---:|---:|---:|---:|",
         f"| {_inr(s['equity_value'])} | {_inr(s['cost_value'])} | {_inr(s['unrealised_pnl'])} | "
         f"{_pc(s['return_on_cost'], True)} | {_inr(s['day_pnl'])} | {_inr(s['available_cash'])} | "
         f"{_inr(s['mutual_fund_value'])} |", ""]
    if rv.breaches:
        L += ["## Limit breaches", "", "| limit | subject | value | cap |", "|---|---|---:|---:|"]
        for b in rv.breaches:
            v = b["value"] if b["limit"] == "min_holdings" else _pc(b["value"])
            cap = b["cap"] if b["limit"] == "min_holdings" else _pc(b["cap"])
            L.append(f"| {b['limit']} | {b['subject']} | {v} | {cap} |")
        L.append("")
    L += ["## Allocation", "", "| holding | sector | weight | value | return on cost | today |",
          "|---|---|---:|---:|---:|---:|"]
    for x in rv.holdings:
        mark = " ⁱ" if x.get("sector_source") == "industry" else ""
        L.append(f"| {x['tradingsymbol']} | {x['sector']}{mark} | {_pc(x['weight'])} | {_inr(x['market_value'])} | "
                 f"{_pc(x['return_on_cost'], True)} | {_pc(x['day_change_fraction'], True)} |")
    if any(x.get("sector_source") == "industry" for x in rv.holdings):
        L += ["", "<sub>ⁱ sector from IndianAPI's industry (seeds/industry_sector_map.csv); the name is "
              "outside the desk universe.</sub>"]
    L += ["", "### Sector exposure", "", "| sector | weight | names |", "|---|---:|---:|"]
    L += [f"| {x['sector']} | {_pc(x['weight'])} | {x['names']} |" for x in rv.sectors]
    L += ["", f"Concentration: HHI {_num(c['hhi'], 3)} (≈{_num(c['effective_names'], 1)} effective names); "
          f"top five hold {_pc(c['top5_weight'])}; largest {c['largest']} at {_pc(c['largest_weight'])}.", ""]
    p = rv.performers
    L += ["## Winners and laggards", "",
          "**Winners (return on cost):** " + (", ".join(f"{x['tradingsymbol']} {_pc(x['return_on_cost'], True)}"
                                                        for x in p["winners"]) or "—"),
          "",
          "**Laggards:** " + (", ".join(f"{x['tradingsymbol']} {_pc(x['return_on_cost'], True)}"
                                        for x in p["laggards"]) or "—"), ""]
    if rv.unusual_moves:
        L += ["**Unusual moves today:** " + ", ".join(f"{x['tradingsymbol']} {_pc(x['day_change_fraction'], True)}"
                                                      for x in rv.unusual_moves), ""]
    f = rv.fundamentals
    if f.get("per_holding"):
        L += ["## Valuation and income", "",
              f"From {f['source']}, covering {_pc(f['covered_weight'])} of the book. Book P/E "
              f"{_num(f['portfolio_pe'], 1)} (over {_pc(f['pe_covered_weight'])}); dividend yield "
              f"{_pc(f['portfolio_dividend_yield'])} (over {_pc(f['dividend_covered_weight'])})."
              + (f" Loss-making: {', '.join(f['loss_making'])}." if f["loss_making"] else ""), "",
              "| holding | industry | P/E | P/B | dividend yield | ROE | target vs price |",
              "|---|---|---:|---:|---:|---:|---:|"]
        for sym, x in f["per_holding"].items():
            L.append(f"| {sym} | {x.get('industry') or '—'} | {_num(x.get('pe_ratio'), 1)} | "
                     f"{_num(x.get('pb_ratio'), 1)} | {_pc(x.get('dividend_yield'))} | {_pc(x.get('roe'))} | "
                     f"{_pc(x.get('target_upside'), True)} |")
        L += ["", f"<sub>{f['note']}</sub>", ""]
    if rv.market_lists or rv.market_context.get("top_gainers") or rv.market_context.get("top_losers"):
        L += ["## On today's market lists", ""]
        for x in rv.market_lists:
            L.append(f"- **{x['tradingsymbol']}** ({_pc(x['weight'])} of the book): {x['tool']} · "
                     f"{x['list_name']} #{x['rank']} ({_pc(x['percent_change'], True)})")
        ctx = rv.market_context
        for label, key in (("Top gainers", "top_gainers"), ("Top losers", "top_losers")):
            if ctx.get(key):
                L.append(f"- {label} in the market: " + ", ".join(
                    f"{x.get('tradingsymbol') or x.get('company_name')} {_pc(x.get('percent_change'), True)}"
                    for x in ctx[key]))
        L.append("")
    if rv.news:
        L += ["## In the news", ""]
        for sym, items in rv.news.items():
            for n in items[:3]:
                when = f" ({n['published']})" if n.get("published") else ""
                L.append(f"- **{sym}**: {n['headline']}{when}")
        L.append("")
    m = rv.market_move
    if m["holdings"]:
        L += ["## Today's market move", "",
              f"{rk['benchmark']} moved {_pc(m['benchmark_day_return'], True)} (as of {str(m['as_of'])[:10]}). "
              "Beta-implied against actual moves; flagged rows moved for their own reasons:", "",
              "| holding | beta | expected | actual | residual |", "|---|---:|---:|---:|---:|"]
        L += [f"| {x['tradingsymbol']}{' ⚑' if x['flag'] else ''} | {_num(x['beta'])} | {_pc(x['expected'], True)} | "
              f"{_pc(x['actual'], True)} | {_pc(x['residual'], True)} |" for x in m["holdings"]]
        L.append("")
    if "portfolio_volatility" in rk:
        L += ["## Risk", "",
              f"Over {rk['lookback_sessions']} sessions, covering {_pc(rk['covered_weight'])} of the book: "
              f"volatility {_pc(rk['portfolio_volatility'])}, beta {_num(rk['portfolio_beta'])}, "
              f"max drawdown {_pc(rk['max_drawdown'])}.", "",
              "| window | this book | " + rk["benchmark"] + " |", "|---|---:|---:|",
              f"| 1 month | {_pc(rk['portfolio_return_1m'], True)} | {_pc(rk['benchmark_return_1m'], True)} |",
              f"| 3 months | {_pc(rk['portfolio_return_3m'], True)} | {_pc(rk['benchmark_return_3m'], True)} |",
              "", f"<sub>{rk['note']}</sub>", ""]
    co = rv.correlations
    if co["negative_pairs"] or co["high_pairs"]:
        L += ["### Correlation", ""]
        if co["high_pairs"]:
            L.append("Moving together (one bet held twice): " + ", ".join(
                f"{x['a']}/{x['b']} {_num(x['correlation'])}" for x in co["high_pairs"]))
        if co["negative_pairs"]:
            L.append("Moving against each other: " + ", ".join(
                f"{x['a']}/{x['b']} {_num(x['correlation'])}" for x in co["negative_pairs"]))
        L.append("")
    pr = rv.proposal
    L += ["## Proposed rebalance (for you to review)", "", pr["note"], ""]
    if pr["trades"]:
        L += [f"Method: {pr['method']}, within the caps. Turnover {_pc(pr.get('turnover_fraction'))}, "
              f"estimated NSE costs {_inr(pr.get('estimated_cost'))}; volatility after "
              f"{_pc(pr.get('volatility_after'))}, beta after {_num(pr.get('beta_after'))}.", "",
              "| holding | side | quantity | ≈ value | weight now → target |", "|---|---|---:|---:|---|"]
        L += [f"| {t['tradingsymbol']} | {t['side']} | {t['quantity']} | {_inr(t['value'])} | "
              f"{_pc(t['weight_now'])} → {_pc(t['weight_target'])} |" for t in pr["trades"]]
        L.append("")
    if rv.gaps:
        L += ["## What this review cannot see", ""] + [f"- {g}" for g in rv.gaps] + [""]
    return "\n".join(L)


def write(rv: Review, out_dir: Path | None = None) -> tuple[Path, Path]:
    out = out_dir or REPORT_DIR
    out.mkdir(parents=True, exist_ok=True)
    md, js = out / f"{rv.snapshot_date}.md", out / f"{rv.snapshot_date}.json"
    md.write_text(rv.to_markdown(), encoding="utf-8")
    js.write_text(rv.to_json(), encoding="utf-8")
    return md, js
