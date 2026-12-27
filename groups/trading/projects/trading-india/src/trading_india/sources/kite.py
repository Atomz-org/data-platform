"""Zerodha Kite account snapshots, read-only (ADR-0010).

This repository holds no broker credentials and calls no broker API. An agent
reads the user's account through the official Kite MCP server (`kite` in
.mcp.json; OAuth lives in the agent's client), using only the read modes in
gate.yaml `broker:`, and saves each result verbatim as JSON under a dated
snapshot folder:

    data/kite/<YYYY-MM-DD>/profile.json        portfolio mode=profile
    data/kite/<YYYY-MM-DD>/margins.json        portfolio mode=margins
    data/kite/<YYYY-MM-DD>/holdings*.json      portfolio mode=holdings (one file per page)
    data/kite/<YYYY-MM-DD>/positions*.json     portfolio mode=positions
    data/kite/<YYYY-MM-DD>/mf_holdings.json    mutual_funds mode=holdings
    data/kite/<YYYY-MM-DD>/historical/<SYMBOL>.json   market mode=historical, interval=day
                                                       (NIFTY50.json for the benchmark)
    data/kite/<YYYY-MM-DD>/orders.json, trades.json, mf_orders.json, mf_sips.json,
                           gtt_triggers.json         `tst kite pull` only (ADR-0015)

This source lands those files. `data/` is gitignored, so none of it is ever
committed. Two deliberate departures from "land raw only", both for privacy:

* the profile lands entitlements only (broker, user type, exchanges, products,
  order types). The client ID, name, short name, email and avatar never reach the
  warehouse;
* the account is identified by `account_ref`, a salted SHA-256 of the client ID.
  The salt is created once in the snapshot folder. This is a reference, not
  anonymisation: whoever holds the salt can recompute it.

`KITE_USER_ID` (optional, in `.env`) guards against landing someone else's
snapshot: a profile whose client ID differs is refused. `KITE_ACCOUNT_SALT` replaces the
salt file where there is none to keep, as on a GitHub runner.

`tst kite pull` (`trading_india.portfolio.kite_connect`, ADR-0015) writes the same folders
from Kite Connect's REST API, with orders, trades, mutual fund orders, SIPs and GTTs too.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import secrets
from collections.abc import Iterator
from datetime import date, datetime
from pathlib import Path
from typing import Any

import dlt

from trading_india import catalog
from trading_india._compat import annotate

log = logging.getLogger(__name__)

PROFILE_FIELDS = ("broker", "user_type", "exchanges", "products", "order_types")
PII_FIELDS = ("user_id", "user_name", "user_shortname", "email", "avatar_url", "meta")
BENCHMARK_FILE = "NIFTY50"


def snapshot_root() -> Path:
    env = os.environ.get("KITE_SNAPSHOT_DIR")
    return Path(env) if env else catalog.DATA_DIR / "kite"


def snapshot_dirs(root: Path | None = None) -> list[tuple[date, Path]]:
    """Every `<YYYY-MM-DD>/` folder under the snapshot root, oldest first."""
    root = root or snapshot_root()
    out = []
    for p in sorted(root.glob("*")) if root.exists() else []:
        try:
            out.append((date.fromisoformat(p.name), p))
        except ValueError:
            continue
    return out


# ------------------------------------------------------------- parsing ----
def load_json(path: Path) -> Any:
    """A saved MCP result: the JSON text itself, or the MCP content-block list around it."""
    obj = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(obj, list) and obj and isinstance(obj[0], dict) and obj[0].get("type") == "text":
        obj = json.loads(obj[0]["text"])
    if isinstance(obj, dict) and "structuredContent" in obj:
        obj = obj["structuredContent"]
    return obj


def rows_of(obj: Any) -> list[dict[str, Any]]:
    """Rows from any of the shapes Kite returns.

    MCP paginated `{"data": [...], "pagination": {...}}`, the Kite REST envelope
    `{"status": "success", "data": ...}`, a bare list, or REST positions
    `{"net": [...], "day": [...]}` (each row tagged with its view, as the MCP does).
    """
    if isinstance(obj, dict) and "data" in obj:
        obj = obj["data"]
    if isinstance(obj, dict) and ("net" in obj or "day" in obj):
        return [{**r, "view": view} for view in ("day", "net") for r in obj.get(view) or []]
    if isinstance(obj, dict) and "candles" in obj:
        obj = obj["candles"]
    if isinstance(obj, list):
        return [r for r in obj if isinstance(r, (dict, list))]
    return []


def _salt(root: Path) -> str:
    env = os.environ.get("KITE_ACCOUNT_SALT", "").strip()
    if env:       # a runner has no salt file: the workflow passes the holder's (ADR-0015)
        return env
    f = root / ".account_salt"
    if not f.exists():
        root.mkdir(parents=True, exist_ok=True)
        f.write_text(secrets.token_hex(16), encoding="utf-8")
        f.chmod(0o600)
    return f.read_text(encoding="utf-8").strip()


def account_salt(root: Path | None = None) -> str:
    """The salt behind every account_ref: KITE_ACCOUNT_SALT, or the snapshot root's file."""
    return _salt(root or snapshot_root())


def account_ref(user_id: str, root: Path | None = None) -> str:
    root = root or snapshot_root()
    return hashlib.sha256(f"{_salt(root)}:{user_id}".encode()).hexdigest()[:16]


def _profile(folder: Path) -> dict[str, Any] | None:
    f = folder / "profile.json"
    if not f.exists():
        return None
    obj = load_json(f)
    return obj.get("data", obj) if isinstance(obj, dict) else None


def snapshot_account(folder: Path) -> str:
    """The account a snapshot folder belongs to; refuses a profile that is not KITE_USER_ID's."""
    prof = _profile(folder)
    if not prof or not prof.get("user_id"):
        return "unknown"
    expected = os.environ.get("KITE_USER_ID", "").strip()
    if expected and prof["user_id"].strip().upper() != expected.upper():
        raise ValueError(f"{folder.name}: snapshot profile is not the account in KITE_USER_ID; "
                         "refusing to land another person's data")
    return account_ref(prof["user_id"], folder.parent)


def _files(folder: Path, stem: str) -> list[Path]:
    return sorted(folder.glob(f"{stem}.json")) + sorted(folder.glob(f"{stem}_*.json"))


def _num(v: Any) -> float | None:
    try:
        return None if v is None or v == "" else float(v)
    except (TypeError, ValueError):
        return None


def _candle_date(v: Any) -> date | None:
    if isinstance(v, str) and v:
        return datetime.fromisoformat(v.replace("Z", "+00:00")).date() if "T" in v or " " in v \
            else date.fromisoformat(v[:10])
    return None


def _snapshots() -> Iterator[tuple[date, Path, str]]:
    for d, folder in snapshot_dirs():
        yield d, folder, snapshot_account(folder)


# ------------------------------------------------------------ resources ----
NUM = {"data_type": "double"}
TXT = {"data_type": "text"}


@dlt.resource(name="kite_profile", write_disposition="merge", primary_key="profile_id",
              columns={"profile_id": {**TXT, "nullable": False}, "snapshot_date": {"data_type": "date"}})
@annotate(
    source="kite",
    concept="BrokerAccount",
    grain="one account per snapshot date",
    description="The account's entitlements from Kite (portfolio mode=profile). Client ID, name, "
                "email and avatar are dropped before landing (ADR-0010). profile_id (snapshot date "
                "and account_ref) is the row's key; account_ref names the account, as in every "
                "Kite resource.",
    roles={"profile_id": "natural_key", "account_ref": "foreign_key",
           "snapshot_date": "event_time", "broker": "status_enum", "user_type": "status_enum",
           "exchanges": "free_text", "products": "free_text", "order_types": "free_text"},
)
def kite_profile() -> Iterator[dict[str, Any]]:
    for d, folder, acct in _snapshots():
        prof = _profile(folder)
        if not prof:
            continue
        row = {k: (",".join(v) if isinstance(v, list) else v) for k, v in prof.items()
               if k in PROFILE_FIELDS}
        yield {"profile_id": f"{d}|{acct}", "account_ref": acct, "snapshot_date": d, **row}


@dlt.resource(name="kite_margins", write_disposition="merge", primary_key="funds_id",
              columns={"funds_id": {**TXT, "nullable": False}, "snapshot_date": {"data_type": "date"},
                       "net": NUM, "available_cash": NUM, "opening_balance": NUM,
                       "live_balance": NUM, "collateral": NUM, "utilised_debits": NUM})
@annotate(
    source="kite",
    concept="FundsSnapshot",
    grain="one account segment per snapshot date",
    description="Funds per segment (portfolio mode=margins): net, available cash and debits.",
    roles={"funds_id": "natural_key", "account_ref": "foreign_key", "snapshot_date": "event_time",
           "segment": "status_enum", "enabled": "flag", "net": "money_amount",
           "available_cash": "money_amount", "opening_balance": "money_amount",
           "live_balance": "money_amount", "collateral": "money_amount",
           "utilised_debits": "money_amount"},
    links={"account_ref": "BrokerAccount"},
    currency="INR",
)
def kite_margins() -> Iterator[dict[str, Any]]:
    for d, folder, acct in _snapshots():
        f = folder / "margins.json"
        if not f.exists():
            continue
        obj = load_json(f)
        obj = obj.get("data", obj) if isinstance(obj, dict) else {}
        for segment, m in (obj or {}).items():
            if not isinstance(m, dict):
                continue
            avail, used = m.get("available") or {}, m.get("utilised") or {}
            yield {"funds_id": f"{d}|{acct}|{segment}", "account_ref": acct, "snapshot_date": d,
                   "segment": segment, "enabled": bool(m.get("enabled", True)),
                   "net": _num(m.get("net")), "available_cash": _num(avail.get("cash")),
                   "opening_balance": _num(avail.get("opening_balance")),
                   "live_balance": _num(avail.get("live_balance")),
                   "collateral": _num(avail.get("collateral")),
                   "utilised_debits": _num(used.get("debits"))}


HOLDING_FIELDS = ("tradingsymbol", "exchange", "isin", "instrument_token", "product")
HOLDING_NUMS = ("quantity", "t1_quantity", "average_price", "last_price", "close_price", "pnl",
                "day_change", "day_change_percentage")


@dlt.resource(name="kite_holdings", write_disposition="merge", primary_key="holding_id",
              columns={"holding_id": {**TXT, "nullable": False}, "snapshot_date": {"data_type": "date"},
                       **{k: NUM for k in HOLDING_NUMS}, "instrument_token": {"data_type": "bigint"}})
@annotate(
    source="kite",
    concept="Holding",
    grain="one demat holding per account per snapshot date",
    description="Demat holdings with P&L (portfolio mode=holdings, type=full), as Kite reports "
                "them. quantity excludes T1 shares, which are in t1_quantity.",
    roles={"holding_id": "natural_key", "account_ref": "foreign_key", "snapshot_date": "event_time",
           "tradingsymbol": "foreign_key", "exchange": "foreign_key", "isin": "status_enum",
           "instrument_token": "foreign_key", "product": "status_enum", "quantity": "quantity",
           "t1_quantity": "quantity", "average_price": "unit_price", "last_price": "unit_price",
           "close_price": "unit_price", "pnl": "money_amount", "day_change": "unit_price",
           "day_change_percentage": "ratio_statistic"},
    links={"account_ref": "BrokerAccount", "tradingsymbol": "Instrument", "exchange": "Exchange"},
    currency="INR",
)
def kite_holdings() -> Iterator[dict[str, Any]]:
    for d, folder, acct in _snapshots():
        for f in _files(folder, "holdings"):
            for r in rows_of(load_json(f)):
                if not isinstance(r, dict) or not r.get("tradingsymbol"):
                    continue
                yield {"holding_id": f"{d}|{acct}|{r.get('exchange', '')}|{r['tradingsymbol']}",
                       "account_ref": acct, "snapshot_date": d,
                       **{k: r.get(k) for k in HOLDING_FIELDS},
                       **{k: _num(r.get(k)) for k in HOLDING_NUMS}}


POSITION_NUMS = ("quantity", "overnight_quantity", "average_price", "last_price", "close_price",
                 "value", "pnl", "m2m", "unrealised", "realised", "buy_quantity", "sell_quantity")


@dlt.resource(name="kite_positions", write_disposition="merge", primary_key="position_id",
              columns={"position_id": {**TXT, "nullable": False}, "snapshot_date": {"data_type": "date"},
                       **{k: NUM for k in POSITION_NUMS}})
@annotate(
    source="kite",
    concept="Position",
    grain="one position per view (day | net) per account per snapshot date",
    description="Open positions (portfolio mode=positions). The day and net views describe the "
                "same exposure and are never summed; analyse net.",
    roles={"position_id": "natural_key", "account_ref": "foreign_key", "snapshot_date": "event_time",
           "tradingsymbol": "foreign_key", "exchange": "foreign_key", "product": "status_enum",
           "view": "status_enum", "quantity": "quantity", "overnight_quantity": "quantity",
           "average_price": "unit_price", "last_price": "unit_price", "close_price": "unit_price",
           "value": "money_amount", "pnl": "money_amount", "m2m": "money_amount",
           "unrealised": "money_amount", "realised": "money_amount",
           "buy_quantity": "quantity", "sell_quantity": "quantity"},
    links={"account_ref": "BrokerAccount", "tradingsymbol": "Instrument", "exchange": "Exchange"},
    currency="INR",
)
def kite_positions() -> Iterator[dict[str, Any]]:
    for d, folder, acct in _snapshots():
        for f in _files(folder, "positions"):
            for r in rows_of(load_json(f)):
                if not isinstance(r, dict) or not r.get("tradingsymbol"):
                    continue
                view = r.get("view", "net")
                yield {"position_id": f"{d}|{acct}|{view}|{r.get('exchange', '')}|"
                                      f"{r['tradingsymbol']}|{r.get('product', '')}",
                       "account_ref": acct, "snapshot_date": d, "view": view,
                       "tradingsymbol": r["tradingsymbol"], "exchange": r.get("exchange"),
                       "product": r.get("product"),
                       **{k: _num(r.get(k)) for k in POSITION_NUMS}}


@dlt.resource(name="kite_mf_holdings", write_disposition="merge", primary_key="holding_id",
              columns={"holding_id": {**TXT, "nullable": False}, "snapshot_date": {"data_type": "date"},
                       "quantity": NUM, "average_price": NUM, "last_price": NUM, "pnl": NUM})
@annotate(
    source="kite",
    concept="Holding",
    grain="one mutual fund holding per account per snapshot date",
    description="Coin mutual fund holdings (mutual_funds mode=holdings). Units are fractional.",
    roles={"holding_id": "natural_key", "account_ref": "foreign_key", "snapshot_date": "event_time",
           "tradingsymbol": "foreign_key", "fund": "free_text", "folio": "status_enum",
           "quantity": "quantity", "average_price": "unit_price", "last_price": "unit_price",
           "pnl": "money_amount"},
    links={"account_ref": "BrokerAccount"},
    currency="INR",
)
def kite_mf_holdings() -> Iterator[dict[str, Any]]:
    for d, folder, acct in _snapshots():
        for f in _files(folder, "mf_holdings"):
            for r in rows_of(load_json(f)):
                if not isinstance(r, dict) or not r.get("tradingsymbol"):
                    continue
                yield {"holding_id": f"{d}|{acct}|{r['tradingsymbol']}|{r.get('folio', '')}",
                       "account_ref": acct, "snapshot_date": d,
                       "tradingsymbol": r["tradingsymbol"], "fund": r.get("fund"),
                       "folio": r.get("folio"),
                       **{k: _num(r.get(k)) for k in ("quantity", "average_price", "last_price", "pnl")}}


@dlt.resource(name="kite_candles", write_disposition="merge", primary_key="candle_id",
              columns={"candle_id": {**TXT, "nullable": False}, "trade_date": {"data_type": "date"},
                       "open": NUM, "high": NUM, "low": NUM, "close": NUM,
                       "volume": {"data_type": "bigint"}})
@annotate(
    source="kite",
    concept="PriceBar",
    grain="one instrument per NSE session",
    description="Daily candles from Kite (market mode=historical, interval=day) for the holdings "
                "and the NIFTY 50 benchmark (tradingsymbol NIFTY50). Unadjusted, as Kite serves them.",
    roles={"candle_id": "natural_key", "tradingsymbol": "foreign_key", "trade_date": "event_time",
           "open": "unit_price", "high": "unit_price", "low": "unit_price", "close": "unit_price",
           "volume": "quantity"},
    rename={"open": "open_price", "high": "high_price", "low": "low_price", "close": "close_price"},
    links={"tradingsymbol": "Instrument"},
    currency="INR",
)
def kite_candles() -> Iterator[dict[str, Any]]:
    for _d, folder, _acct in _snapshots():
        for f in sorted((folder / "historical").glob("*.json")):
            symbol = f.stem.upper()
            for r in rows_of(load_json(f)):
                if isinstance(r, list) and len(r) >= 5:          # REST candle arrays
                    r = dict(zip(("date", "open", "high", "low", "close", "volume"), r, strict=False))
                day = _candle_date(r.get("date")) if isinstance(r, dict) else None
                if day is None:
                    continue
                yield {"candle_id": f"{symbol}|{day}", "tradingsymbol": symbol, "trade_date": day,
                       **{k: _num(r.get(k)) for k in ("open", "high", "low", "close")},
                       "volume": int(_num(r.get("volume")) or 0)}


# --- account activity, from `tst kite pull` (ADR-0015) ------------------------
# Kite answers /orders and /trades with the day's only, so daily pulls build the history.
# An order's key is its account and Kite's order ID: a later snapshot of the same order (a
# status that moved) replaces the earlier one. `placed_by` and a GTT's `user_id` are the client ID
# and never land.
ORDER_NUMS = ("quantity", "price", "trigger_price", "average_price", "filled_quantity",
              "pending_quantity", "cancelled_quantity", "disclosed_quantity")
ORDER_TEXT = ("order_id", "exchange_order_id", "parent_order_id", "status", "status_message",
              "variety", "tradingsymbol", "exchange", "transaction_type", "order_type", "product",
              "validity", "tag")


def _rows(folder: Path, stem: str) -> Iterator[dict[str, Any]]:
    for f in _files(folder, stem):
        for r in rows_of(load_json(f)):
            if isinstance(r, dict):
                yield r


def _ts(v: Any) -> str | None:
    return str(v) if v not in (None, "") else None


@dlt.resource(name="kite_orders", write_disposition="merge", primary_key=["account_ref", "order_id"],
              columns={"order_id": {**TXT, "nullable": False}, "account_ref": {**TXT, "nullable": False},
                       "snapshot_date": {"data_type": "date"},
                       "order_timestamp": TXT, "exchange_timestamp": TXT,
                       **{k: NUM for k in ORDER_NUMS}})
@annotate(
    source="kite",
    concept="BrokerOrder",
    grain="one order per account, as last seen",
    description="Equity and F&O orders of the day (GET /orders), as Kite reports them after "
                "the close: status, type, product, quantities and prices. placed_by, the client "
                "ID, is dropped. Read only: the desk never places, changes or cancels an order.",
    roles={"order_id": "natural_key", "account_ref": "foreign_key",
           "snapshot_date": "reference_date", "order_timestamp": "event_time",
           "exchange_timestamp": "event_time", "exchange_order_id": "free_text",
           "parent_order_id": "free_text", "status": "status_enum", "status_message": "free_text",
           "variety": "status_enum", "tradingsymbol": "foreign_key", "exchange": "foreign_key",
           "transaction_type": "status_enum", "order_type": "status_enum", "product": "status_enum",
           "validity": "status_enum", "tag": "free_text", "quantity": "quantity",
           "price": "unit_price", "trigger_price": "unit_price", "average_price": "unit_price",
           "filled_quantity": "quantity", "pending_quantity": "quantity",
           "cancelled_quantity": "quantity", "disclosed_quantity": "quantity"},
    links={"account_ref": "BrokerAccount", "tradingsymbol": "Instrument", "exchange": "Exchange"},
    currency="INR",
)
def kite_orders() -> Iterator[dict[str, Any]]:
    for d, folder, acct in _snapshots():
        for r in _rows(folder, "orders"):
            if not r.get("order_id"):
                continue
            yield {"account_ref": acct, "snapshot_date": d,
                   **{k: (str(r[k]) if r.get(k) is not None else None) for k in ORDER_TEXT},
                   "order_timestamp": _ts(r.get("order_timestamp")),
                   "exchange_timestamp": _ts(r.get("exchange_timestamp")),
                   **{k: _num(r.get(k)) for k in ORDER_NUMS}}


@dlt.resource(name="kite_trades", write_disposition="merge",
              primary_key=["account_ref", "exchange", "trade_id"],
              columns={"trade_id": {**TXT, "nullable": False}, "account_ref": {**TXT, "nullable": False},
                       "exchange": {**TXT, "nullable": False}, "snapshot_date": {"data_type": "date"},
                       "fill_timestamp": TXT, "quantity": NUM, "average_price": NUM})
@annotate(
    source="kite",
    concept="Trade",
    grain="one fill per account",
    description="Fills of the day's orders (GET /trades): quantity and price per fill.",
    roles={"trade_id": "natural_key", "account_ref": "foreign_key",
           "order_id": "foreign_key", "snapshot_date": "reference_date",
           "fill_timestamp": "event_time", "tradingsymbol": "foreign_key",
           "exchange": "foreign_key", "transaction_type": "status_enum", "product": "status_enum",
           "quantity": "quantity", "average_price": "unit_price"},
    links={"account_ref": "BrokerAccount", "order_id": "BrokerOrder", "tradingsymbol": "Instrument",
           "exchange": "Exchange"},
    currency="INR",
)
def kite_trades() -> Iterator[dict[str, Any]]:
    for d, folder, acct in _snapshots():
        for r in _rows(folder, "trades"):
            if not r.get("trade_id"):
                continue
            yield {"account_ref": acct, "snapshot_date": d, "trade_id": str(r["trade_id"]),
                   "order_id": str(r.get("order_id") or ""), "tradingsymbol": r.get("tradingsymbol"),
                   "exchange": r.get("exchange") or "", "transaction_type": r.get("transaction_type"),
                   "product": r.get("product"),
                   "fill_timestamp": _ts(r.get("fill_timestamp") or r.get("exchange_timestamp")),
                   "quantity": _num(r.get("quantity")), "average_price": _num(r.get("average_price"))}


@dlt.resource(name="kite_mf_orders", write_disposition="merge", primary_key=["account_ref", "order_id"],
              columns={"order_id": {**TXT, "nullable": False}, "account_ref": {**TXT, "nullable": False},
                       "snapshot_date": {"data_type": "date"},
                       "order_timestamp": TXT, "quantity": NUM, "amount": NUM,
                       "average_price": NUM, "last_price": NUM})
@annotate(
    source="kite",
    concept="MutualFundOrder",
    grain="one mutual fund order per account, as last seen",
    description="Coin mutual fund orders (GET /mf/orders): purchases and redemptions with "
                "amount, units and NAV. placed_by is dropped.",
    roles={"order_id": "natural_key", "account_ref": "foreign_key",
           "snapshot_date": "reference_date", "order_timestamp": "event_time",
           "tradingsymbol": "status_enum", "fund": "free_text", "folio": "status_enum",
           "status": "status_enum", "transaction_type": "status_enum",
           "purchase_type": "status_enum", "variety": "status_enum", "quantity": "quantity",
           "amount": "money_amount", "average_price": "unit_price", "last_price": "unit_price"},
    links={"account_ref": "BrokerAccount"},
    currency="INR",
)
def kite_mf_orders() -> Iterator[dict[str, Any]]:
    for d, folder, acct in _snapshots():
        for r in _rows(folder, "mf_orders"):
            if not r.get("order_id"):
                continue
            yield {"account_ref": acct, "snapshot_date": d, "order_id": str(r["order_id"]),
                   **{k: r.get(k) for k in ("tradingsymbol", "fund", "folio", "status",
                                            "transaction_type", "purchase_type", "variety")},
                   "order_timestamp": _ts(r.get("order_timestamp")),
                   **{k: _num(r.get(k)) for k in ("quantity", "amount", "average_price", "last_price")}}


@dlt.resource(name="kite_mf_sips", write_disposition="merge",
              primary_key=["snapshot_date", "account_ref", "sip_id"],
              columns={"sip_id": {**TXT, "nullable": False}, "account_ref": {**TXT, "nullable": False},
                       "snapshot_date": {"data_type": "date", "nullable": False},
                       "instalment_amount": NUM, "instalments": NUM, "completed_instalments": NUM,
                       "pending_instalments": NUM, "next_instalment": {"data_type": "date"}})
@annotate(
    source="kite",
    concept="MutualFundSip",
    grain="one SIP per account per snapshot date",
    description="Systematic investment plans (GET /mf/sips): fund, status, frequency, "
                "instalment amount and progress, as of each snapshot.",
    roles={"sip_id": "natural_key", "account_ref": "foreign_key",
           "snapshot_date": "event_time", "tradingsymbol": "status_enum", "fund": "free_text",
           "status": "status_enum", "frequency": "status_enum", "transaction_type": "status_enum",
           "instalment_amount": "money_amount", "instalments": "quantity",
           "completed_instalments": "quantity", "pending_instalments": "quantity",
           "next_instalment": "reference_date"},
    links={"account_ref": "BrokerAccount"},
    currency="INR",
)
def kite_mf_sips() -> Iterator[dict[str, Any]]:
    for d, folder, acct in _snapshots():
        for r in _rows(folder, "mf_sips"):
            if not r.get("sip_id"):
                continue
            nxt = r.get("next_instalment")
            yield {"account_ref": acct, "snapshot_date": d, "sip_id": str(r["sip_id"]),
                   **{k: r.get(k) for k in ("tradingsymbol", "fund", "status", "frequency",
                                            "transaction_type")},
                   **{k: _num(r.get(k)) for k in ("instalment_amount", "instalments",
                                                  "completed_instalments", "pending_instalments")},
                   "next_instalment": _candle_date(nxt) if isinstance(nxt, str) else None}


@dlt.resource(name="kite_gtt_triggers", write_disposition="merge",
              primary_key=["snapshot_date", "account_ref", "gtt_id"],
              columns={"gtt_id": {**TXT, "nullable": False}, "account_ref": {**TXT, "nullable": False},
                       "snapshot_date": {"data_type": "date", "nullable": False},
                       "last_price": NUM, "legs": {"data_type": "bigint"}, "leg_quantity": NUM,
                       "created_at": TXT, "expires_at": TXT})
@annotate(
    source="kite",
    concept="GttTrigger",
    grain="one GTT per account per snapshot date",
    description="Good-till-triggered orders standing in the account (GET /gtt/triggers): "
                "type, status, trigger prices and the first leg. user_id, the client ID, is "
                "dropped. Read only: the desk never creates, changes or deletes a GTT.",
    roles={"gtt_id": "natural_key", "account_ref": "foreign_key",
           "snapshot_date": "event_time", "trigger_type": "status_enum", "status": "status_enum",
           "tradingsymbol": "foreign_key", "exchange": "foreign_key",
           "trigger_values": "free_text", "last_price": "unit_price", "legs": "quantity",
           "leg_transaction_type": "status_enum", "leg_product": "status_enum",
           "leg_quantity": "quantity", "created_at": "event_time", "expires_at": "event_time"},
    links={"account_ref": "BrokerAccount", "tradingsymbol": "Instrument", "exchange": "Exchange"},
    currency="INR",
)
def kite_gtt_triggers() -> Iterator[dict[str, Any]]:
    for d, folder, acct in _snapshots():
        for r in _rows(folder, "gtt_triggers"):
            if r.get("id") is None:
                continue
            cond, legs = r.get("condition") or {}, r.get("orders") or []
            first = legs[0] if legs and isinstance(legs[0], dict) else {}
            yield {"account_ref": acct, "snapshot_date": d, "gtt_id": str(r["id"]), "trigger_type": r.get("type"), "status": r.get("status"),
                   "tradingsymbol": cond.get("tradingsymbol"), "exchange": cond.get("exchange"),
                   "trigger_values": ",".join(str(v) for v in cond.get("trigger_values") or []),
                   "last_price": _num(cond.get("last_price")), "legs": len(legs),
                   "leg_transaction_type": first.get("transaction_type"),
                   "leg_product": first.get("product"), "leg_quantity": _num(first.get("quantity")),
                   "created_at": _ts(r.get("created_at")), "expires_at": _ts(r.get("expires_at"))}


@dlt.source(name="kite")
def kite_source():
    if not snapshot_dirs():
        log.info("kite: no snapshots under %s; nothing to land (see the hedge-fund-manager skill)",
                 snapshot_root())
    return (kite_profile, kite_margins, kite_holdings, kite_positions, kite_mf_holdings, kite_candles,
            kite_orders, kite_trades, kite_mf_orders, kite_mf_sips, kite_gtt_triggers)
