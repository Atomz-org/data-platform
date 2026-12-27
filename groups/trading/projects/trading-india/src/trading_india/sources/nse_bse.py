"""Live NSE/BSE market data from the Live-NSE-BSE MCP (IndianAPI), as saved snapshots.

`vendor/Live-NSE-BSE-MCP` is an MCP server over IndianAPI's Indian stock market
API: company fundamentals, analyst views, trending stocks, 52-week highs and
lows, most-active lists, price shockers, mutual funds and commodities. Agents
reach it as the optional `live-nse-bse` server (`tst vendor serve
Live-NSE-BSE-MCP`, which runs the pinned commit in its own environment with only
`ISE_API_KEY` passed to it). This repository never calls IndianAPI itself. An
agent saves each tool result verbatim under a dated folder, and this source
lands those files:

    data/nse_bse/<YYYY-MM-DD>/stock/<SYMBOL>.json         get_stock_data(name=<company>)
    data/nse_bse/<YYYY-MM-DD>/target_price/<SYMBOL>.json  get_analyst_recommendations(stock_id=...)
    data/nse_bse/<YYYY-MM-DD>/trending.json               get_trending_stocks
    data/nse_bse/<YYYY-MM-DD>/52_week_high_low.json       get_52_week_high_low
    data/nse_bse/<YYYY-MM-DD>/nse_most_active.json        get_nse_most_active
    data/nse_bse/<YYYY-MM-DD>/bse_most_active.json        get_bse_most_active
    data/nse_bse/<YYYY-MM-DD>/price_shockers.json         get_price_shockers
    data/nse_bse/<YYYY-MM-DD>/<anything else>.json        landed as a document only

`<SYMBOL>` is the NSE trading symbol (the name Kite uses), so fundamentals join
holdings by file name, whatever company name was searched.

The payloads are IndianAPI's JSON, which differs per endpoint and is not
versioned, so the source lands it in shapes that survive change:

* `nse_bse_stock_metrics`: every scalar in a stock or target-price payload, one row
  each, with its section path, key, display name and raw text value. dbt picks the
  headline numbers (P/E, P/B, dividend yield, ROE, EPS) with the rules in
  `seeds/fundamental_metric_map.csv`; the portfolio review applies the same file;
* `nse_bse_news`: the news items in a stock payload;
* `nse_bse_market_movers`: every row of every market list. The list's field
  names are resolved to fixed columns at landing (each endpoint names them
  differently); values stay raw text and the item is kept whole in `raw_item`;
* `nse_bse_documents`: every saved file, verbatim, so no tool result is lost.

`data/` is gitignored. IndianAPI's terms govern the data; none of it is committed.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import os
import re
from collections.abc import Iterator
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import dlt

from trading_india import catalog
from trading_india._compat import annotate

log = logging.getLogger(__name__)

MOVER_FILES = ("trending", "52_week_high_low", "nse_most_active", "bse_most_active", "price_shockers")
SUBJECT_DIRS = ("stock", "target_price")
LABEL_KEYS = ("displayName", "display_name", "label", "title", "name")
NEWS_KEY = re.compile(r"(?i)news")

# A list row's fields under the names each endpoint uses.
ALIASES: dict[str, tuple[str, ...]] = {
    "ticker": ("ticker_id", "ticker", "tickerId", "symbol", "nse_code", "nseCode", "NSE_code",
               "bse_code", "bseCode", "ric"),
    "company_name": ("company_name", "company", "companyName", "commonName", "name"),
    "price": ("price", "last_price", "ltp", "current_price", "currentPrice", "close"),
    "percent_change": ("percent_change", "percentChange", "change_percent", "pChange", "per_change"),
    "volume": ("volume", "total_volume", "totalVolume"),
    "year_high": ("52_week_high", "year_high", "yearHigh", "high52Week", "52WeekHigh", "high_52_week"),
    "year_low": ("52_week_low", "year_low", "yearLow", "low52Week", "52WeekLow", "low_52_week"),
    "exchange": ("exchange_type", "exchange"),
}
NEWS_ALIASES: dict[str, tuple[str, ...]] = {
    "headline": ("headline", "title", "heading", "name"),
    "published": ("date", "pubDate", "published", "publishedAt", "publishDate", "time", "created"),
    "url": ("url", "link", "newsUrl", "news_url"),
    "source": ("source", "publisher", "provider"),
}


def snapshot_root() -> Path:
    env = os.environ.get("NSE_BSE_SNAPSHOT_DIR")
    return Path(env) if env else catalog.DATA_DIR / "nse_bse"


def snapshot_dirs(root: Path | None = None) -> list[tuple[date, Path]]:
    root = root or snapshot_root()
    out = []
    for p in sorted(root.glob("*")) if root.exists() else []:
        try:
            out.append((date.fromisoformat(p.name), p))
        except ValueError:
            continue
    return out


def snapshot_on_or_before(d: date, root: Path | None = None) -> Path | None:
    """The latest market snapshot taken on or before `d` (the review's as-of rule)."""
    found = [p for day, p in snapshot_dirs(root) if day <= d]
    return found[-1] if found else None


# ------------------------------------------------------------- parsing ----
def load_result(path: Path) -> Any:
    """A saved tool result as JSON.

    Accepts the JSON itself, an MCP content-block list around it, or the server's
    text form, which puts a label line before the JSON ("Stock Data for X:\\n\\n{...}").
    """
    text = path.read_text(encoding="utf-8")
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        obj = text
    if isinstance(obj, dict) and "structuredContent" in obj:
        obj = obj["structuredContent"]
    if isinstance(obj, dict) and isinstance(obj.get("content"), list):
        obj = obj["content"]
    if isinstance(obj, list) and obj and isinstance(obj[0], dict) and obj[0].get("type") == "text":
        obj = "\n".join(b.get("text", "") for b in obj if isinstance(b, dict))
    if isinstance(obj, str):
        return _json_in(obj)
    return obj


def _json_in(text: str) -> Any:
    starts = [i for i in (text.find("{"), text.find("[")) if i >= 0]
    if not starts:
        raise ValueError("no JSON in tool result")
    if text[:min(starts)].lstrip().lower().startswith("error"):
        raise ValueError(text.strip().splitlines()[0])
    obj, _ = json.JSONDecoder().raw_decode(text[min(starts):])
    return obj


def _scalar(v: Any) -> bool:
    return isinstance(v, (str, int, float, bool)) and v != ""


def _text(v: Any) -> str:
    return str(v).lower() if isinstance(v, bool) else str(v)


def walk_metrics(obj: Any, path: tuple[str, ...] = ()) -> Iterator[dict[str, Any]]:
    """Every scalar in a payload as (section, key, display_name, value_text).

    A `{"displayName"/"key"/"value"}` item (IndianAPI's key-metric shape) is one
    metric; any other scalar is a metric named by its key. List positions are not
    part of the section, and news lists are left to `news_items`.
    """
    section = ".".join(path)
    if isinstance(obj, dict):
        label = next((obj[k] for k in LABEL_KEYS if isinstance(obj.get(k), str) and obj[k]), None)
        key = obj.get("key") if isinstance(obj.get("key"), str) and obj.get("key") else None
        if "value" in obj and (label or key) and (_scalar(obj["value"]) or obj["value"] is None):
            if obj["value"] is not None:
                yield {"section": section, "metric_key": key or label, "display_name": label,
                       "value_text": _text(obj["value"])}
            return
        for k, v in obj.items():
            if _scalar(v):
                yield {"section": section, "metric_key": str(k), "display_name": None,
                       "value_text": _text(v)}
            elif isinstance(v, (dict, list)) and not NEWS_KEY.search(str(k)):
                yield from walk_metrics(v, (*path, str(k)))
    elif isinstance(obj, list):
        for v in obj:
            if isinstance(v, (dict, list)):
                yield from walk_metrics(v, path)


def _pick(item: dict[str, Any], names: tuple[str, ...]) -> Any:
    return next((item[n] for n in names if n in item and _scalar(item[n])), None)


def news_items(obj: Any) -> Iterator[dict[str, Any]]:
    """News entries from any list under a key containing "news"."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if NEWS_KEY.search(str(k)) and isinstance(v, list):
                for item in v:
                    if isinstance(item, dict):
                        row = {c: _pick(item, names) for c, names in NEWS_ALIASES.items()}
                        if row["headline"]:
                            yield {c: (_text(x) if x is not None else None) for c, x in row.items()}
            elif isinstance(v, (dict, list)):
                yield from news_items(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from news_items(v)


def mover_rows(obj: Any, path: tuple[str, ...] = ()) -> Iterator[dict[str, Any]]:
    """Rows of every list of named instruments in a market-list payload."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (dict, list)):
                yield from mover_rows(v, (*path, str(k)))
    elif isinstance(obj, list):
        rank = 0
        for item in obj:
            if isinstance(item, dict) and _pick(item, ALIASES["company_name"] + ALIASES["ticker"]):
                rank += 1
                row = {c: _pick(item, names) for c, names in ALIASES.items()}
                yield {"list_name": ".".join(path) or "list", "rank": rank,
                       **{c: (_text(x) if x is not None else None) for c, x in row.items()},
                       "raw_item": json.dumps({k: v for k, v in item.items() if _scalar(v) or v is None},
                                              ensure_ascii=False, sort_keys=True)}
            elif isinstance(item, (dict, list)):
                yield from mover_rows(item, path)


def number(text: Any) -> float | None:
    """IndianAPI's numbers arrive as text ("1,234.50", "2.3%"). The same rule as staging."""
    if text is None:
        return None
    try:
        return float(str(text).replace(",", "").replace("%", "").strip())
    except ValueError:
        return None


def ticker(text: Any) -> str | None:
    """A list's ticker as an NSE-style symbol: upper case, exchange suffix removed."""
    if not text:
        return None
    t = str(text).strip().upper()
    return re.sub(r"[.:](NS|NSE|BO|BSE)$", "", t) or None


def company_key(name: Any) -> str:
    """A company name reduced for matching ("HDFC Bank Ltd." -> "hdfcbank")."""
    s = re.sub(r"(?i)\b(limited|ltd|the|and|co|company|corporation|corp|inc)\b", " ", str(name or ""))
    return re.sub(r"[^a-z0-9]", "", s.lower())


# --------------------------------------------- headline metrics (shared) ----
@lru_cache(maxsize=1)
def metric_rules() -> tuple[re.Pattern[str], list[dict[str, Any]]]:
    """`seeds/fundamental_metric_map.csv`: the one rule set for dbt and the review."""
    with (catalog.SEEDS_DIR / "fundamental_metric_map.csv").open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    exclude = next(re.compile(r["pattern"]) for r in rows if r["metric"] == "__exclude__")
    rules = [{"metric": r["metric"], "priority": int(r["priority"]), "kind": r["kind"],
              "scale": float(r["scale"]) if r["scale"] else None, "pattern": re.compile(r["pattern"])}
             for r in rows if r["metric"] != "__exclude__"]
    return exclude, sorted(rules, key=lambda r: (r["metric"], r["priority"]))


def match_text(m: dict[str, Any]) -> str:
    """What a rule is matched against; staging builds the same string."""
    return f"{m.get('section') or ''}|{m.get('metric_key') or ''}|{m.get('display_name') or ''}"


def headline_metrics(metrics: list[dict[str, Any]]) -> dict[str, Any]:
    """P/E, P/B, dividend yield, ROE, EPS, … from one payload's metrics, with the key each came from.

    For each metric the lowest-priority rule that matches anything wins; among its
    matches the first in document order. Excluded sections (peers, statements,
    forecasts) never supply a headline number.
    """
    exclude, rules = metric_rules()
    out: dict[str, Any] = {"matched": {}}
    for metric in dict.fromkeys(r["metric"] for r in rules):
        for rule in (r for r in rules if r["metric"] == metric):
            hit = None
            for m in metrics:
                if exclude.search(m.get("section") or ""):
                    continue
                if not rule["pattern"].search(match_text(m)):
                    continue
                if rule["kind"] == "num":
                    v = number(m.get("value_text"))
                    if v is None:
                        continue
                    hit = v * (rule["scale"] or 1.0)
                else:
                    hit = m.get("value_text")
                out["matched"][metric] = f"{m.get('section') or ''}:{m.get('metric_key')}"
                break
            if hit is not None:
                out[metric] = hit
                break
    return out


@lru_cache(maxsize=1)
def sector_rules() -> list[tuple[re.Pattern[str], str]]:
    with (catalog.SEEDS_DIR / "industry_sector_map.csv").open(encoding="utf-8", newline="") as fh:
        rows = sorted(csv.DictReader(fh), key=lambda r: int(r["priority"]))
    return [(re.compile(r["pattern"]), r["sector"]) for r in rows]


def desk_sector(industry: str | None) -> str | None:
    """IndianAPI's industry in the desk's sector names (seeds/industry_sector_map.csv)."""
    if not industry:
        return None
    return next((s for pat, s in sector_rules() if pat.search(industry)), None)


# ------------------------------------------------------------ resources ----
TXT = {"data_type": "text"}


def _subject_files(folder: Path) -> Iterator[tuple[str, str, Path]]:
    for sub in SUBJECT_DIRS:
        for f in sorted((folder / sub).glob("*.json")):
            yield sub, f.stem.upper(), f


def _safe(f: Path) -> Any:
    try:
        return load_result(f)
    except (ValueError, json.JSONDecodeError) as e:
        log.warning("nse_bse: skipping %s: %s", f, e)
        return None


@dlt.resource(name="nse_bse_stock_metrics", write_disposition="merge", primary_key="metric_id",
              columns={"metric_id": {**TXT, "nullable": False}, "snapshot_date": {"data_type": "date"},
                       "seq": {"data_type": "bigint"}, "display_name": TXT, "value_text": TXT})
@annotate(
    source="nse_bse",
    concept="FundamentalMetric",
    grain="one reported value per instrument per tool per snapshot date",
    description="Every scalar in IndianAPI's company payload (get_stock_data) and analyst target "
                "payload (get_analyst_recommendations), with its section path and raw text value. "
                "Headline ratios are picked in dbt by seeds/fundamental_metric_map.csv.",
    roles={"metric_id": "natural_key", "snapshot_date": "event_time", "tradingsymbol": "foreign_key",
           "tool": "status_enum", "seq": "ordinal", "section": "status_enum",
           "metric_key": "status_enum", "display_name": "free_text", "value_text": "free_text"},
    links={"tradingsymbol": "Instrument"},
)
def nse_bse_stock_metrics() -> Iterator[dict[str, Any]]:
    for d, folder in snapshot_dirs():
        for tool, symbol, f in _subject_files(folder):
            obj = _safe(f)
            for seq, m in enumerate(walk_metrics(obj) if obj is not None else ()):
                yield {"metric_id": f"{d}|{tool}|{symbol}|{seq}", "snapshot_date": d,
                       "tradingsymbol": symbol, "tool": tool, "seq": seq, **m}


@dlt.resource(name="nse_bse_news", write_disposition="merge", primary_key="news_id",
              columns={"news_id": {**TXT, "nullable": False}, "snapshot_date": {"data_type": "date"},
                       "published": TXT, "url": TXT, "source": TXT})
@annotate(
    source="nse_bse",
    concept="NewsItem",
    grain="one news item per instrument per snapshot date",
    description="Recent news IndianAPI attaches to a company (get_stock_data). Headlines and links "
                "only; the article text is not landed.",
    roles={"news_id": "natural_key", "snapshot_date": "event_time", "tradingsymbol": "foreign_key",
           "headline": "free_text", "published": "free_text", "url": "free_text", "source": "free_text"},
    links={"tradingsymbol": "Instrument"},
)
def nse_bse_news() -> Iterator[dict[str, Any]]:
    for d, folder in snapshot_dirs():
        for tool, symbol, f in _subject_files(folder):
            if tool != "stock":
                continue
            obj = _safe(f)
            for n in news_items(obj) if obj is not None else ():
                h = hashlib.sha256(f"{n['headline']}|{n.get('published')}".encode()).hexdigest()[:12]
                yield {"news_id": f"{d}|{symbol}|{h}", "snapshot_date": d, "tradingsymbol": symbol, **n}


@dlt.resource(name="nse_bse_market_movers", write_disposition="merge", primary_key="mover_id",
              columns={"mover_id": {**TXT, "nullable": False}, "snapshot_date": {"data_type": "date"},
                       "rank": {"data_type": "bigint"},
                       **{c: TXT for c in ALIASES}, "raw_item": TXT})
@annotate(
    source="nse_bse",
    concept="MarketMover",
    grain="one instrument on one market list per snapshot date",
    description="Rows of IndianAPI's market lists: trending gainers and losers, 52-week highs and "
                "lows, NSE and BSE most active, price shockers. Field names are resolved per "
                "endpoint; values are raw text and the item is kept in raw_item.",
    roles={"mover_id": "natural_key", "snapshot_date": "event_time", "tool": "status_enum",
           "list_name": "status_enum", "rank": "ordinal", "ticker": "foreign_key",
           "company_name": "free_text", "price": "free_text", "percent_change": "free_text",
           "volume": "free_text", "year_high": "free_text", "year_low": "free_text",
           "exchange": "status_enum", "raw_item": "free_text"},
    links={"ticker": "Instrument"},
)
def nse_bse_market_movers() -> Iterator[dict[str, Any]]:
    for d, folder in snapshot_dirs():
        for stem in MOVER_FILES:
            f = folder / f"{stem}.json"
            obj = _safe(f) if f.exists() else None
            for r in mover_rows(obj) if obj is not None else ():
                yield {"mover_id": f"{d}|{stem}|{r['list_name']}|{r['rank']}", "snapshot_date": d,
                       "tool": stem, **r}


@dlt.resource(name="nse_bse_documents", write_disposition="merge", primary_key="document_id",
              columns={"document_id": {**TXT, "nullable": False}, "snapshot_date": {"data_type": "date"},
                       "subject": TXT, "payload": TXT})
@annotate(
    source="nse_bse",
    concept="MarketDataDocument",
    grain="one saved tool result per snapshot date",
    description="Every saved Live-NSE-BSE tool result verbatim (mutual funds, commodities, industry "
                "search, forecasts, historical statistics, and the files parsed above), as JSON text.",
    roles={"document_id": "natural_key", "snapshot_date": "event_time", "tool": "status_enum",
           "subject": "foreign_key", "payload": "free_text"},
)
def nse_bse_documents() -> Iterator[dict[str, Any]]:
    for d, folder in snapshot_dirs():
        for f in sorted(folder.rglob("*.json")):
            rel = f.relative_to(folder)
            obj = _safe(f)
            if obj is None:
                continue
            nested = len(rel.parts) > 1
            yield {"document_id": f"{d}|{rel.as_posix()}", "snapshot_date": d,
                   "tool": rel.parts[0] if nested else f.stem,
                   "subject": f.stem.upper() if nested else None,
                   "payload": json.dumps(obj, ensure_ascii=False)}


@dlt.source(name="nse_bse")
def nse_bse_source():
    if not snapshot_dirs():
        log.info("nse_bse: no snapshots under %s; nothing to land (see docs/live-nse-bse.md)",
                 snapshot_root())
    return nse_bse_stock_metrics, nse_bse_news, nse_bse_market_movers, nse_bse_documents
