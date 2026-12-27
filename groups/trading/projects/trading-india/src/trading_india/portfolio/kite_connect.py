"""Kite Connect, read-only (ADR-0015): pull the user's own account into a snapshot folder.

    uv run tst kite login --push     # sign in to Kite in your browser; today's token, here and in Actions
    uv run tst kite pull             # every read endpoint into data/kite/<IST date>/
    uv run tst kite status --check   # is today's token here, and does Kite accept it?
    uv run tst kite runs             # the daily job's encrypted results, decrypted into data/

The client sends GET to the paths in `READ_ONLY` and to nothing else. That list equals
gate.yaml `broker.kite_connect` (toolkit/tests/test_kite_gate.py). The one other request
is the login exchange at `SESSION`. It turns the request token from the user's own
browser login into the day's access token. No order, GTT or alert endpoint is reachable,
and nothing here knows a password or a TOTP.

A pull saves each response verbatim in the layout ADR-0010 set for MCP snapshots, so the
`kite` source lands a pull and an MCP snapshot alike. `_manifest.json` records each
endpoint's status and row count, never a value.

Credentials come from the environment (`KITE_API_KEY`, `KITE_ACCESS_TOKEN`, `KITE_USER_ID`,
as the `kite-daily` workflow sets them), or from the gitignored `secrets.toml` (`[kite]`,
see secrets.example.toml; `TST_SECRETS` moves it). The API secret is read only by the login.
"""

from __future__ import annotations

import hashlib
import http.server
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

from trading_india import catalog
from trading_india.sources import kite

BASE_URL = "https://api.kite.trade"
LOGIN_URL = "https://kite.zerodha.com/connect/login"
# The read-only allow-list. gate.yaml broker.kite_connect holds the same list.
READ_ONLY = (
    "/user/profile",
    "/user/margins",
    "/portfolio/holdings",
    "/portfolio/positions",
    "/orders",
    "/trades",
    "/mf/holdings",
    "/mf/orders",
    "/mf/sips",
    "/gtt/triggers",
    "/instruments/historical/{token}/{interval}",
)
SESSION = "/session/token"
IST = timezone(timedelta(hours=5, minutes=30))
NIFTY50_TOKEN = 256265
HISTORY_DAYS = 400
ENVIRONMENT = "kite"

# Each account endpoint and the snapshot file it lands as (ADR-0010's names).
FILES = {
    "/user/profile": "profile.json",
    "/user/margins": "margins.json",
    "/portfolio/holdings": "holdings.json",
    "/portfolio/positions": "positions.json",
    "/orders": "orders.json",
    "/trades": "trades.json",
    "/mf/holdings": "mf_holdings.json",
    "/mf/orders": "mf_orders.json",
    "/mf/sips": "mf_sips.json",
    "/gtt/triggers": "gtt_triggers.json",
}

Transport = Callable[[str, str, dict[str, str], bytes | None], tuple[int, bytes]]


def _urllib(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


# ---------------------------------------------------------------- errors ----
class KiteError(RuntimeError):
    def __init__(self, status: int, error_type: str, message: str):
        super().__init__(f"Kite {status} {error_type}: {message}")
        self.status, self.error_type = status, error_type


class TokenExpired(KiteError):
    """Kite no longer accepts the access token: it is past 06:00 IST, or it was revoked."""


LOGIN_HINT = ("the Kite access token has expired or was revoked. Sign in again on your own "
              "machine: `uv run tst kite login --push` (ADR-0015)")


def _pattern(template: str) -> re.Pattern[str]:
    parts = re.split(r"\{\w+\}", template)
    return re.compile("^" + "[A-Za-z0-9_-]+".join(re.escape(p) for p in parts) + "$")


_ALLOWED = tuple(_pattern(p) for p in READ_ONLY)


def allowed(path: str) -> bool:
    """A path on the read-only list, path parameters filled in."""
    return any(rx.match(path) for rx in _ALLOWED)


def _envelope(status: int, raw: bytes) -> dict[str, Any]:
    try:
        obj = json.loads(raw.decode("utf-8") or "{}")
    except (UnicodeDecodeError, json.JSONDecodeError):
        obj = {}
    if status == 200 and isinstance(obj, dict) and obj.get("status") == "success":
        return obj
    kind = str(obj.get("error_type") or "HTTPError") if isinstance(obj, dict) else "HTTPError"
    msg = str(obj.get("message") or "") if isinstance(obj, dict) else ""
    cls = TokenExpired if kind == "TokenException" else KiteError
    raise cls(status, kind, msg[:200])


# ---------------------------------------------------------------- client ----
@dataclass
class Client:
    """GET-only Kite Connect client over the read-only list."""

    api_key: str
    access_token: str
    transport: Transport = _urllib
    base_url: str = BASE_URL
    requests: list[str] = field(default_factory=list)

    def get(self, path: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        if not allowed(path):
            raise PermissionError(f"`{path}` is not on the read-only list (gate.yaml "
                                  "broker.kite_connect). Rule 1: nothing here trades.")
        url = self.base_url + path + (f"?{urlencode(params)}" if params else "")
        headers = {"X-Kite-Version": "3",
                   "Authorization": f"token {self.api_key}:{self.access_token}"}
        self.requests.append(path)
        return _envelope(*self.transport("GET", url, headers, None))


def exchange(api_key: str, api_secret: str, request_token: str,
             transport: Transport = _urllib) -> dict[str, str]:
    """The login exchange: the request token from the user's browser login, signed with the
    API secret, for the day's access token. Kite's reply also carries the user's name and
    email; only the token and the client ID (for the account check) are kept."""
    checksum = hashlib.sha256(f"{api_key}{request_token}{api_secret}".encode()).hexdigest()
    body = urlencode({"api_key": api_key, "request_token": request_token,
                      "checksum": checksum}).encode()
    headers = {"X-Kite-Version": "3", "Content-Type": "application/x-www-form-urlencoded"}
    data = _envelope(*transport("POST", BASE_URL + SESSION, headers, body)).get("data") or {}
    if not data.get("access_token"):
        raise KiteError(200, "SessionError", "the login exchange returned no access token")
    return {"access_token": str(data["access_token"]), "user_id": str(data.get("user_id") or "")}


# ----------------------------------------------------------- credentials ----
def secrets_path() -> Path:
    env = os.environ.get("TST_SECRETS")
    return Path(env).expanduser() if env else catalog.REPO_ROOT / "secrets.toml"


def read_secrets(path: Path | None = None) -> dict[str, str]:
    path = path or secrets_path()
    if not path.exists():
        return {}
    table = tomllib.loads(path.read_text(encoding="utf-8")).get("kite") or {}
    return {k: str(v) for k, v in table.items()}


def credentials(path: Path | None = None) -> dict[str, str]:
    """The environment first (as in Actions), then secrets.toml."""
    s = read_secrets(path)
    return {
        "api_key": os.environ.get("KITE_API_KEY") or s.get("api_key", ""),
        "access_token": os.environ.get("KITE_ACCESS_TOKEN") or s.get("access_token", ""),
        "user_id": os.environ.get("KITE_USER_ID") or s.get("user_id", ""),
        "access_token_date": "" if os.environ.get("KITE_ACCESS_TOKEN")
        else s.get("access_token_date", ""),
    }


def set_values(text: str, values: dict[str, str], table: str = "kite") -> str:
    """`text` with each key of `[table]` set to its value; every other line kept as it was."""
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.strip() == f"[{table}]"), None)
    if start is None:
        lines += ["", f"[{table}]"]
        start = len(lines) - 1
    end = next((i for i in range(start + 1, len(lines)) if lines[i].lstrip().startswith("[")),
               len(lines))
    for key, value in values.items():
        new = f"{key} = {json.dumps(value)}"
        hit = next((i for i in range(start + 1, end)
                    if re.match(rf"^\s*{re.escape(key)}\s*=", lines[i])), None)
        if hit is None:
            lines.insert(end, new)
            end += 1
        else:
            lines[hit] = new
    return "\n".join(lines) + "\n"


def _write_private(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.chmod(0o600)
    tmp.replace(path)


# ------------------------------------------------------------------ pull ----
@dataclass
class Pulled:
    folder: Path
    endpoints: list[dict[str, Any]]

    @property
    def ok(self) -> bool:
        return all(e["status"] != "failed" for e in self.endpoints)


def _count(obj: dict[str, Any]) -> int:
    data = obj.get("data")
    if isinstance(data, dict) and ("net" in data or "day" in data):
        return len(data.get("net") or [])
    if isinstance(data, dict) and "candles" in data:
        return len(data.get("candles") or [])
    if isinstance(data, dict):
        return 1 if "user_type" in data or "broker" in data else len(data)
    return len(data) if isinstance(data, list) else 0


HISTORICAL = "/instruments/historical/{token}/day"


def public(endpoints: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A pull's endpoints as a public log may show them: endpoint, status and counts.

    An instrument token, like a file named for a symbol, says which stocks the account
    holds, so the daily candles fold into one line that counts instruments and candles.
    The full record stays in `_manifest.json`, inside the snapshot folder.
    """
    out = [{k: e[k] for k in ("endpoint", "status", "rows", "error") if k in e}
           for e in endpoints if not e["endpoint"].startswith("/instruments/historical/")]
    hist = [e for e in endpoints if e["endpoint"].startswith("/instruments/historical/")]
    if hist:
        n = {s: sum(e["status"] == s for e in hist) for s in ("ok", "skipped", "failed")}
        errors = sorted({e["error"] for e in hist if e.get("error")})
        out.append({"endpoint": HISTORICAL,
                    "status": "failed" if n["failed"] else "ok" if n["ok"] else "skipped",
                    "rows": sum(e["rows"] for e in hist), "instruments": n["ok"],
                    **({"failed": n["failed"]} if n["failed"] else {}),
                    **({"error": ", ".join(errors)} if errors else {})})
    return out


def _save(folder: Path, name: str, obj: dict[str, Any]) -> None:
    _write_private(folder / name, json.dumps(obj, ensure_ascii=False, indent=1))


def pull(client: Client, root: Path | None = None, day: date | None = None,
         history_days: int = HISTORY_DAYS, expected_user: str = "") -> Pulled:
    """Every read endpoint into `<root>/<IST date>/`, the profile first.

    The profile proves the token (TokenExpired stops the pull before anything is written)
    and, with `expected_user`, that the account is the one asked for. An endpoint Kite
    refuses for want of an add-on or a segment is recorded as skipped. Daily candles cover
    the holdings and the NIFTY 50 benchmark over `history_days`.
    """
    day = day or datetime.now(IST).date()
    folder = (root or kite.snapshot_root()) / day.isoformat()
    profile = client.get("/user/profile")
    uid = str((profile.get("data") or {}).get("user_id") or "")
    if expected_user and uid.upper() != expected_user.strip().upper():
        raise PermissionError("the token belongs to another Kite account than KITE_USER_ID; "
                              "refusing to save another person's data")
    log: list[dict[str, Any]] = []

    def record(endpoint: str, file: str, status: str, rows: int = 0, error: str = "") -> None:
        log.append({"endpoint": endpoint, "file": file, "status": status, "rows": rows,
                    **({"error": error} if error else {})})

    _save(folder, FILES["/user/profile"], profile)
    record("/user/profile", FILES["/user/profile"], "ok", 1)
    holdings: dict[str, Any] = {}
    for path, name in FILES.items():
        if path == "/user/profile":
            continue
        try:
            obj = client.get(path)
        except TokenExpired:
            raise
        except KiteError as e:
            record(path, name, "skipped" if e.error_type in ("PermissionException", "InputException")
                   else "failed", error=e.error_type)
            continue
        _save(folder, name, obj)
        record(path, name, "ok", _count(obj))
        if path == "/portfolio/holdings":
            holdings = obj

    symbols = {"NIFTY50": NIFTY50_TOKEN}
    for r in kite.rows_of(holdings):
        sym, tok = str(r.get("tradingsymbol") or "").upper(), r.get("instrument_token")
        if sym and tok and re.fullmatch(r"[A-Z0-9&_-]+", sym):
            symbols.setdefault(sym, int(tok))
    span = {"from": (day - timedelta(days=history_days)).isoformat(), "to": day.isoformat()}
    for sym, tok in symbols.items():
        endpoint, name = f"/instruments/historical/{tok}/day", f"historical/{sym}.json"
        try:
            obj = client.get(endpoint, span)
        except TokenExpired:
            raise
        except KiteError as e:
            if e.error_type == "PermissionException":   # no historical-data add-on
                record(HISTORICAL, "historical/", "skipped",
                       error=e.error_type)
                break
            record(endpoint, name, "failed", error=e.error_type)
            continue
        _save(folder, name, obj)
        record(endpoint, name, "ok", _count(obj))
    _write_private(folder / "_manifest.json", json.dumps(
        {"source": "kite_connect", "pulled_at": datetime.now(IST).isoformat(timespec="seconds"),
         "endpoints": log}, indent=1))
    return Pulled(folder, log)


# ----------------------------------------------------------------- login ----
def request_token_from(url: str) -> str:
    """The request token in the URL Kite redirected the browser to."""
    q = parse_qs(urlparse(url.strip()).query)
    if (q.get("status") or ["success"])[0] != "success" or not q.get("request_token"):
        raise ValueError("that URL carries no successful Kite login (no request_token)")
    return q["request_token"][0]


def catch_redirect(port: int, timeout: float = 300.0) -> str:
    """Serve one request on 127.0.0.1:`port`, the app's redirect URL, and return its token."""
    got: dict[str, str] = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            try:
                got["token"] = request_token_from(self.path)
                msg, code = "Signed in. You can close this tab and go back to the terminal.", 200
            except ValueError as e:
                msg, code = str(e), 400
            self.send_response(code)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(msg.encode())

        def log_message(self, *args):   # keep the token out of the terminal
            pass

    with http.server.HTTPServer(("127.0.0.1", port), Handler) as srv:
        srv.timeout = timeout
        deadline = datetime.now().timestamp() + timeout
        while "token" not in got and datetime.now().timestamp() < deadline:
            srv.handle_request()
    if "token" not in got:
        raise TimeoutError(f"no Kite redirect reached 127.0.0.1:{port}; try `--paste`")
    return got["token"]


def gh_secret(name: str, value: str, repo: str | None = None) -> None:
    """Set a secret of the `kite` environment through gh, the value on stdin, never argv."""
    cmd = ["gh", "secret", "set", name, "--env", ENVIRONMENT] + (["--repo", repo] if repo else [])
    subprocess.run(cmd, input=value, text=True, check=True, capture_output=True)


def gh_variable(name: str, value: str, repo: str | None = None) -> None:
    """Set a variable of the `kite` environment: a value that is public by nature, a public key."""
    cmd = ["gh", "variable", "set", name, "--env", ENVIRONMENT] + (["--repo", repo] if repo else [])
    subprocess.run(cmd, input=value, text=True, check=True, capture_output=True)


def login(path: Path | None = None, *, push: bool = False, paste: bool = False, port: int = 5010,
          browser: bool = True, repo: str | None = None,
          transport: Transport = _urllib, ask: Callable[[str], str] = input) -> int:
    path = path or secrets_path()
    s = read_secrets(path)
    if not s.get("api_key") or not s.get("api_secret"):
        print(f"{path}: [kite] needs api_key and api_secret (copy secrets.example.toml)",
              file=sys.stderr)
        return 2
    url = f"{LOGIN_URL}?{urlencode({'v': '3', 'api_key': s['api_key']})}"
    print(f"Sign in to Kite in your browser:\n  {url}")
    if browser:
        webbrowser.open(url)
    token = (request_token_from(ask("Paste the URL Kite sent your browser to: ")) if paste
             else catch_redirect(port))
    session = exchange(s["api_key"], s["api_secret"], token, transport)
    want = s.get("user_id", "").strip()
    if want and session["user_id"].upper() != want.upper():
        print("refused: that login is another Kite account than secrets.toml user_id",
              file=sys.stderr)
        return 2
    today = datetime.now(IST).date().isoformat()
    _write_private(path, set_values(path.read_text(encoding="utf-8"),
                                    {"access_token": session["access_token"],
                                     "access_token_date": today}))
    print(f"saved today's access token in {path.name} ({today}, until about 06:00 IST tomorrow)")
    if push:
        pushed = {"KITE_API_KEY": s["api_key"], "KITE_ACCESS_TOKEN": session["access_token"],
                  "KITE_ACCOUNT_SALT": kite.account_salt()}
        if want:
            pushed["KITE_USER_ID"] = want
        for name, value in pushed.items():
            gh_secret(name, value, repo)
        print(f"set {', '.join(pushed)} in the `{ENVIRONMENT}` environment")
        if s.get("age_recipient", "").strip():
            gh_variable("KITE_AGE_RECIPIENT", s["age_recipient"].strip(), repo)
            print("set the variable KITE_AGE_RECIPIENT: the daily job keeps its output, encrypted to it")
    return 0


# ---------------------------------------------------------------- status ----
def status(path: Path | None = None, check: bool = False, transport: Transport = _urllib) -> int:
    c = credentials(path)
    today = datetime.now(IST).date().isoformat()
    print(f"api key:      {'set' if c['api_key'] else 'missing'}")
    if not c["access_token"]:
        print("access token: missing; run `uv run tst kite login`")
        return 1
    dated = c["access_token_date"]
    where = "from the environment" if os.environ.get("KITE_ACCESS_TOKEN") else (dated or "undated")
    print(f"access token: {where}"
          + ("  (not today's: sign in again)" if dated and dated != today else ""))
    if check:
        try:
            Client(c["api_key"], c["access_token"], transport).get("/user/profile")
        except TokenExpired:
            print(f"Kite: {LOGIN_HINT}")
            return 3
        print("Kite: accepts the token")
    return 0


# ------------------------------------------------------ the daily job's results ----
WORKFLOW = "kite-daily.yml"
AGE_IDENTITY = "~/.config/age/kite.txt"
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def unpack(archive: bytes, kite_root: Path | None = None, report_root: Path | None = None) -> list[Path]:
    """Unpack one decrypted kite-daily archive; return the files written.

    `kite/<date>/...` goes under the snapshot root and `report/<file>` under the report
    folder, both private. Anything else is refused before a byte is written: a link, an
    absolute path, a `..`, another top folder. A file already there is kept, so a snapshot
    the user made through the MCP is never overwritten.
    """
    from trading_india.portfolio import review  # noqa: PLC0415  (the science stack, only to unpack)

    roots = {"kite": kite_root or kite.snapshot_root(), "report": report_root or review.REPORT_DIR}
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:*") as tar:
        members = [m for m in tar.getmembers() if not m.isdir()]
        plan = []
        for m in members:
            parts = PurePosixPath(m.name.removeprefix("./")).parts
            ok = (m.isfile() and not PurePosixPath(m.name).is_absolute() and ".." not in parts
                  and len(parts) >= 2 and parts[0] in roots
                  and (parts[0] != "kite" or (len(parts) >= 3 and _DAY.fullmatch(parts[1])))
                  and (parts[0] != "report" or len(parts) == 2))
            if not ok:
                raise ValueError(f"refused archive member {m.name!r}: not a snapshot or report file")
            plan.append((m, roots[parts[0]].joinpath(*parts[1:])))
        written = []
        for m, dest in plan:
            if dest.exists():
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            f = tar.extractfile(m)
            _write_private(dest, f.read().decode("utf-8") if f else "")
            written.append(dest)
    return written


def runs(*, limit: int = 5, repo: str | None = None, identity: Path | None = None,
         kite_root: Path | None = None, report_root: Path | None = None,
         run: Callable[..., Any] = subprocess.run) -> int:
    """Download the newest kite-daily artifacts with gh, decrypt each with age, unpack it."""
    ident = identity or Path(read_secrets().get("age_identity") or AGE_IDENTITY).expanduser()
    if not ident.exists():
        print(f"no age identity at {ident}: make one with `age-keygen -o {ident}` and set its public "
              "key as the kite environment's KITE_AGE_RECIPIENT variable (docs/kite.md)", file=sys.stderr)
        return 2
    where = ["--repo", repo] if repo else []
    listed = run(["gh", "run", "list", "--workflow", WORKFLOW, "--limit", str(limit),
                  "--json", "databaseId,conclusion", *where], capture_output=True, text=True, check=True)
    total = 0
    with tempfile.TemporaryDirectory() as tmp:
        for r in json.loads(listed.stdout or "[]"):
            rid = str(r["databaseId"])
            got = run(["gh", "run", "download", rid, "--pattern", "kite-*", "--dir", f"{tmp}/{rid}", *where],
                      capture_output=True, text=True)
            sealed = sorted(Path(tmp, rid).rglob("*.age")) if got.returncode == 0 else []
            if not sealed:
                print(f"run {rid} ({r.get('conclusion') or 'running'}): no archive (none kept, or expired)")
                continue
            for f in sealed:
                plain = run(["age", "-d", "-i", str(ident), str(f)], capture_output=True, check=True).stdout
                files = unpack(plain, kite_root, report_root)
                total += len(files)
                print(f"run {rid}: {f.name.removesuffix('.tar.gz.age')}, {len(files)} new file(s)")
    print(f"kite runs: {total} new file(s) under {kite_root or kite.snapshot_root()} and the report folder",
          file=sys.stderr)
    return 0
