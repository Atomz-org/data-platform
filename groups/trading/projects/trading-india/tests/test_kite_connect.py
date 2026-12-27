"""The Kite Connect pull reads only, saves Kite's answers as snapshots, and stops on a dead token.

Every response here is made up: a fictional account behind a fake transport. No request
leaves the machine.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from trading_india.portfolio import kite_connect as kc
from trading_india.sources import kite

DAY = date(2026, 12, 24)
FAKE_ID = "ZZ9999"


def ok(data) -> tuple[int, bytes]:
    return 200, json.dumps({"status": "success", "data": data}).encode()


def err(status: int, kind: str, msg: str = "") -> tuple[int, bytes]:
    return status, json.dumps({"status": "error", "error_type": kind, "message": msg}).encode()


ACCOUNT = {
    "/user/profile": ok({"user_id": FAKE_ID, "user_name": "Test Person", "email": "person@example.invalid",
                         "user_type": "individual", "broker": "ZERODHA", "exchanges": ["NSE"],
                         "products": ["CNC"], "order_types": ["LIMIT"]}),
    "/user/margins": ok({"equity": {"enabled": True, "net": 1000.0, "available": {"cash": 1000.0},
                                    "utilised": {"debits": 0.0}},
                         "commodity": {"enabled": False, "net": 0.0, "available": {}, "utilised": {}}}),
    "/portfolio/holdings": ok([{"tradingsymbol": "INFY", "exchange": "NSE", "instrument_token": 408065,
                                "quantity": 4, "average_price": 1400.0, "last_price": 1500.0},
                               {"tradingsymbol": "M&M", "exchange": "NSE", "instrument_token": 519937,
                                "quantity": 2, "average_price": 2800.0, "last_price": 3000.0}]),
    "/portfolio/positions": ok({"net": [{"tradingsymbol": "INFY", "quantity": 1}], "day": []}),
    "/orders": ok([{"order_id": "1", "status": "COMPLETE", "placed_by": FAKE_ID, "tradingsymbol": "INFY",
                    "exchange": "NSE", "transaction_type": "BUY", "order_type": "LIMIT", "product": "CNC",
                    "quantity": 1, "filled_quantity": 1, "price": 1500.0, "average_price": 1499.5,
                    "order_timestamp": "2026-12-24 10:01:02"},
                   {"order_id": "2", "status": "REJECTED", "placed_by": FAKE_ID, "tradingsymbol": "M&M",
                    "exchange": "NSE", "transaction_type": "SELL", "quantity": 2, "filled_quantity": 0}]),
    "/trades": ok([{"trade_id": "9", "order_id": "1", "tradingsymbol": "INFY", "exchange": "NSE",
                    "transaction_type": "BUY", "quantity": 1, "average_price": 1499.5,
                    "fill_timestamp": "2026-12-24 10:01:03"}]),
    "/mf/holdings": ok([]),
    "/mf/orders": ok([{"order_id": "m1", "placed_by": FAKE_ID, "tradingsymbol": "INF000000001",
                       "fund": "Example Index Fund", "status": "COMPLETE", "transaction_type": "BUY",
                       "amount": 5000.0, "quantity": 50.123, "average_price": 99.75}]),
    "/mf/sips": ok([{"sip_id": "s1", "status": "ACTIVE", "fund": "Example Index Fund",
                     "frequency": "monthly", "instalment_amount": 5000.0, "instalments": -1,
                     "completed_instalments": 7, "next_instalment": "2027-01-05"}]),
    "/gtt/triggers": ok([{"id": 77, "user_id": FAKE_ID, "type": "single", "status": "active",
                          "condition": {"exchange": "NSE", "tradingsymbol": "INFY", "trigger_values": [1300.0],
                                        "last_price": 1500.0},
                          "orders": [{"transaction_type": "SELL", "product": "CNC", "quantity": 4,
                                      "price": 1290.0}],
                          "created_at": "2026-12-01 09:00:00", "expires_at": "2027-12-01 09:00:00"}]),
}
CANDLES = ok({"candles": [["2026-12-23T00:00:00+0530", 1, 2, 0.5, 1.5, 100],
                          ["2026-12-24T00:00:00+0530", 1.5, 2, 1, 1.8, 120]]})


class Fake:
    """Kite as a dict: path -> (status, body); historical paths answer with candles."""

    def __init__(self, answers=None, history=CANDLES):
        self.answers, self.history, self.calls = dict(answers or ACCOUNT), history, []

    def __call__(self, method, url, headers, body):
        u = urlparse(url)
        self.calls.append((method, u.path, parse_qs(u.query), headers, body))
        if u.path.startswith("/instruments/historical/"):
            return self.history
        return self.answers.get(u.path, err(404, "GeneralException"))


def client(fake) -> kc.Client:
    return kc.Client("key", "token", fake)


def test_only_listed_reads_leave_the_client():
    fake = Fake()
    for path in ("/orders/regular", "/orders/123", "/gtt/triggers/5", "/session/token",
                 "/instruments/historical/1/day/x", "/alerts", "/user/margins/../../orders/regular"):
        with pytest.raises(PermissionError):
            client(fake).get(path)
    assert fake.calls == [], "a refused path never reaches the transport"
    client(fake).get("/orders")
    client(fake).get("/instruments/historical/256265/day", {"from": "2026-01-01", "to": "2026-12-24"})
    assert [c[0] for c in fake.calls] == ["GET", "GET"]
    assert fake.calls[0][3]["Authorization"] == "token key:token"
    assert fake.calls[0][3]["X-Kite-Version"] == "3"


def test_a_pull_saves_kite_answers_in_the_snapshot_layout(tmp_path):
    fake = Fake()
    got = kc.pull(client(fake), root=tmp_path, day=DAY, history_days=30)
    folder = tmp_path / DAY.isoformat()
    assert got.ok and got.folder == folder
    for name in kc.FILES.values():
        assert (folder / name).exists(), name
    saved = json.loads((folder / "orders.json").read_text())
    assert saved == json.loads(ACCOUNT["/orders"][1]), "the REST answer, verbatim"
    assert sorted(p.name for p in (folder / "historical").glob("*.json")) == ["INFY.json", "M&M.json",
                                                                              "NIFTY50.json"]
    hist = [c for c in fake.calls if c[1].startswith("/instruments/historical/")]
    assert {c[1] for c in hist} == {"/instruments/historical/256265/day",
                                    "/instruments/historical/408065/day",
                                    "/instruments/historical/519937/day"}
    assert hist[0][2] == {"from": ["2026-11-24"], "to": ["2026-12-24"]}
    assert {c[0] for c in fake.calls} == {"GET"}
    rows = {e["endpoint"]: e["rows"] for e in got.endpoints}
    assert rows["/orders"] == 2 and rows["/user/margins"] == 2 and rows["/portfolio/positions"] == 1
    manifest = json.loads((folder / "_manifest.json").read_text())
    assert FAKE_ID not in json.dumps(manifest) and "Test Person" not in json.dumps(manifest)
    assert (folder / "holdings.json").stat().st_mode & 0o077 == 0, "snapshot files are private"


def test_what_a_public_log_shows_names_no_holding(tmp_path, capsys):
    got = kc.pull(client(Fake()), root=tmp_path, day=DAY, history_days=30)
    shown = kc.public(got.endpoints)
    text = json.dumps(shown)
    for secret in ("408065", "519937", "INFY", "M&M", FAKE_ID, ".json"):
        assert secret not in text, f"a public log would show {secret}"
    hist = [e for e in shown if e["endpoint"] == kc.HISTORICAL]
    assert len(hist) == 1 and hist[0]["instruments"] == 3 and hist[0]["status"] == "ok"
    assert hist[0]["rows"] == sum(e["rows"] for e in got.endpoints if "historical" in e["endpoint"])
    assert {e["endpoint"] for e in shown} >= {"/user/profile", "/portfolio/holdings", "/orders"}


def test_the_kite_source_lands_a_pull_like_an_mcp_snapshot(tmp_path, monkeypatch):
    monkeypatch.setenv("KITE_SNAPSHOT_DIR", str(tmp_path))
    monkeypatch.setenv("KITE_ACCOUNT_SALT", "fixed-salt")
    kc.pull(client(Fake()), root=tmp_path, day=DAY, history_days=30)
    holdings = list(kite.kite_holdings())
    assert {h["tradingsymbol"] for h in holdings} == {"INFY", "M&M"}
    assert {c["tradingsymbol"] for c in kite.kite_candles()} == {"INFY", "M&M", "NIFTY50"}
    assert [p.get("user_type") for p in kite.kite_profile()] == ["individual"]
    ref = hashlib.sha256(f"fixed-salt:{FAKE_ID}".encode()).hexdigest()[:16]
    assert {h["account_ref"] for h in holdings} == {ref}, "KITE_ACCOUNT_SALT keeps the ref stable"
    assert not (tmp_path / ".account_salt").exists(), "no salt file where the env gives one"


def test_orders_trades_funds_sips_and_gtts_land_without_the_client_id(tmp_path, monkeypatch):
    monkeypatch.setenv("KITE_SNAPSHOT_DIR", str(tmp_path))
    monkeypatch.setenv("KITE_ACCOUNT_SALT", "fixed-salt")
    kc.pull(client(Fake()), root=tmp_path, day=DAY, history_days=30)
    landed = {name: list(getattr(kite, name)()) for name in
              ("kite_orders", "kite_trades", "kite_mf_orders", "kite_mf_sips", "kite_gtt_triggers")}
    assert [len(landed[n]) for n in landed] == [2, 1, 1, 1, 1]
    assert FAKE_ID not in json.dumps(landed, default=str), "placed_by and user_id never land"
    order = next(o for o in landed["kite_orders"] if o["order_id"] == "1")
    assert order["status"] == "COMPLETE" and order["filled_quantity"] == 1.0 and order["price"] == 1500.0
    assert landed["kite_trades"][0]["order_id"] == "1"
    gtt = landed["kite_gtt_triggers"][0]
    assert (gtt["tradingsymbol"], gtt["trigger_values"], gtt["legs"], gtt["leg_quantity"]) == ("INFY", "1300.0", 1, 4.0)
    assert landed["kite_mf_sips"][0]["next_instalment"] == date(2027, 1, 5)
    later = date(2026, 12, 26)
    fake = Fake({**ACCOUNT, "/orders": ok([{"order_id": "1", "status": "COMPLETE"}]), "/trades": ok([])})
    kc.pull(client(fake), root=tmp_path, day=later, history_days=30)
    keys = [(o["account_ref"], o["order_id"]) for o in kite.kite_orders()]
    assert len(keys) == 3 and len(set(keys)) == 2, "one key per order: the later snapshot replaces it"


def test_a_dead_token_stops_the_pull_before_anything_is_saved(tmp_path):
    fake = Fake({**ACCOUNT, "/user/profile": err(403, "TokenException", "Incorrect `api_key` or `access_token`.")})
    with pytest.raises(kc.TokenExpired):
        kc.pull(client(fake), root=tmp_path, day=DAY)
    assert not (tmp_path / DAY.isoformat()).exists()
    assert "tst kite login --push" in kc.LOGIN_HINT


def test_another_account_is_refused(tmp_path):
    with pytest.raises(PermissionError):
        kc.pull(client(Fake()), root=tmp_path, day=DAY, expected_user="AB1234")
    assert not (tmp_path / DAY.isoformat()).exists()
    kc.pull(client(Fake()), root=tmp_path, day=DAY, expected_user=FAKE_ID.lower())


def test_no_history_add_on_skips_the_candles_not_the_pull(tmp_path):
    fake = Fake(history=err(403, "PermissionException", "Insufficient permission for that call."))
    got = kc.pull(client(fake), root=tmp_path, day=DAY)
    assert got.ok, "a missing add-on is a skip, not a failure"
    hist = [e for e in got.endpoints if "historical" in e["endpoint"]]
    assert [e["status"] for e in hist] == ["skipped"]
    assert len([c for c in fake.calls if "historical" in c[1]]) == 1, "one refusal is enough"
    fake = Fake({**ACCOUNT, "/mf/sips": err(500, "GeneralException")})
    assert not kc.pull(client(fake), root=tmp_path / "x", day=DAY).ok


def test_the_login_exchange_is_signed_and_keeps_only_the_token():
    seen = {}

    def transport(method, url, headers, body):
        seen.update(method=method, path=urlparse(url).path, form=parse_qs(body.decode()))
        return ok({"access_token": "day-token", "user_id": FAKE_ID, "user_name": "Test Person",
                   "email": "person@example.invalid", "api_key": "key"})

    got = kc.exchange("key", "secret", "req-tok", transport)
    assert got == {"access_token": "day-token", "user_id": FAKE_ID}
    assert seen["method"] == "POST" and seen["path"] == kc.SESSION
    assert seen["form"]["checksum"] == [hashlib.sha256(b"keyreq-toksecret").hexdigest()]
    assert "secret" not in json.dumps(seen["form"]), "the API secret is never sent, only its signature"


def test_the_redirect_gives_the_request_token():
    assert kc.request_token_from("http://127.0.0.1:5010/?action=login&type=login&status=success"
                                 "&request_token=abc123") == "abc123"
    for bad in ("http://127.0.0.1:5010/?status=cancelled&request_token=abc",
                "http://127.0.0.1:5010/?action=login"):
        with pytest.raises(ValueError):
            kc.request_token_from(bad)


def test_login_writes_the_day_token_and_leaves_the_rest_of_secrets_toml(tmp_path, monkeypatch):
    f = tmp_path / "secrets.toml"
    f.write_text('# mine\n[kite]\napi_key = "key"\napi_secret = "secret"\naccess_token = "old"\n\n'
                 '[other]\nx = 1\n', encoding="utf-8")
    monkeypatch.setattr(kc.webbrowser, "open", lambda url: None)
    pushed = []
    monkeypatch.setattr(kc, "gh_secret", lambda name, value, repo=None: pushed.append(name))
    monkeypatch.setenv("KITE_ACCOUNT_SALT", "fixed-salt")
    code = kc.login(f, push=True, paste=True, browser=False,
                    transport=lambda *a: ok({"access_token": "new-token", "user_id": FAKE_ID}),
                    ask=lambda prompt: "http://127.0.0.1:5010/?status=success&request_token=rt")
    assert code == 0
    text = f.read_text()
    assert text.startswith("# mine\n[kite]\n") and '[other]\nx = 1' in text
    assert 'access_token = "new-token"' in text and "old" not in text
    assert re.search(r'access_token_date = "\d{4}-\d{2}-\d{2}"', text)
    assert kc.read_secrets(f)["api_secret"] == "secret"
    assert pushed == ["KITE_API_KEY", "KITE_ACCESS_TOKEN", "KITE_ACCOUNT_SALT"], "never the API secret"
    assert f.stat().st_mode & 0o077 == 0


def test_the_client_has_no_write_path():
    src = Path(kc.__file__).read_text(encoding="utf-8")
    methods = re.findall(r'"(GET|POST|PUT|PATCH|DELETE)"', src)
    assert methods.count("POST") == 1 and set(methods) <= {"GET", "POST"}
    assert re.search(r'transport\("POST", BASE_URL \+ SESSION', src), "the one POST is the login exchange"
    assert not re.search(r"(place|modify|cancel|delete)_?(order|gtt|alert)", src, re.I)
