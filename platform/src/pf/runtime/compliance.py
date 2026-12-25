"""GDPR and DORA, enforced where the data moves: inside the dlt run.

A regulation that is only declared is a document. This module is where the two
declarations a project can make become behaviour of every `run_source` call:

    governance/gdpr.yaml   what personal data is processed, why, for how long,
                           and where it may be stored        (`pf.tools.gdpr`)
    governance/dora.yaml   which ICT third parties the pipelines depend on, and
                           the resilience targets they are held to (`pf.tools.dora`)

Each is read only while its tool is enabled for the project in `tools.yaml`. A
file left behind by a disabled tool changes nothing, and a project with neither
tool runs exactly as it did before this module existed.

## What the runtime does

GDPR (Art. 5, 25, 32; pseudonymisation as Art. 4(5) defines it):

  * Every column whose ontology role is PII is pseudonymised *before* dlt
    normalises it — keyed HMAC-SHA256 with a key held in dlt secrets, never in
    code. The raw value therefore never reaches a load package, the staging
    dataset or the warehouse. dlt's own guide salts with a constant in the
    source file; a salt anyone can read is not "additional information kept
    separately", so that recipe is deliberately not the one used here.
  * Pseudonyms are deterministic, so joins and the erasure lookup still work,
    and self-describing (`hmac256:<key id>:<hex>`), so applying the map twice —
    which Dagster does whenever it re-runs an asset over the same resource
    object, because `add_map` mutates in place — is a no-op rather than a hash
    of a hash that no erasure request could ever find again.
  * Completed load packages are deleted and the merge staging dataset is
    truncated after each load. dlt keeps both by default, both are full copies
    of the rows, and an erasure that deletes only from the warehouse cannot
    reach either.

DORA (Regulation (EU) 2022/2554, Art. 9, 10, 17):

  * Request retries, back-off and timeouts are pinned for dlt's HTTP client,
    and a terminally failed load job fails the run instead of committing a
    partial load. Environment variables outrank `.dlt/config.toml`, so a
    project config cannot quietly switch these off.
  * Every run, ok or failed, is written to the platform's `pipeline_runs`
    table. `pf tool dora incidents` derives and classifies incidents from it;
    nothing here stores a verdict.

The key is read from `GDPR__PSEUDONYMISATION_KEY` — dlt's environment spelling of
`[gdpr] pseudonymisation_key` in `.dlt/secrets.toml` — and its absence fails the
run closed. Loading raw PII because a secret was missing is the one failure mode
this module exists to remove.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

GDPR_FILE = "governance/gdpr.yaml"
DORA_FILE = "governance/dora.yaml"

KEY_ENV = "GDPR__PSEUDONYMISATION_KEY"
KEY_SECRET = "gdpr.pseudonymisation_key"
#: 256 bits. A shorter key makes the pseudonyms of a known email list
#: brute-forceable, which turns "pseudonymised" back into "identified".
MIN_KEY_BYTES = 32

PREFIX = "hmac256"
_PSEUDONYM = re.compile(rf"^{PREFIX}:[0-9a-f]{{8}}:[0-9a-f]{{64}}$")

#: Art. 6(1)(a)-(f), spelled as identifiers.
LAWFUL_BASES = ("consent", "contract", "legal_obligation", "vital_interests", "public_task", "legitimate_interests")
#: DORA distinguishes ICT services supporting critical or important functions
#: from the rest (Art. 28, 30); everything stricter keys off that split.
CRITICALITY = ("critical", "important", "standard")
PSEUDONYMISE_MODES = ("hmac", "drop", "none")


class ComplianceError(RuntimeError):
    """A declared obligation the runtime cannot meet. Raised before any row moves."""


# ------------------------------------------------------------ declarations --
@dataclass(frozen=True)
class Activity:
    """One processing activity — a row of the Art. 30(1) record, per dlt resource."""

    resource: str
    purpose: str = ""
    lawful_basis: str = ""
    retention_days: int | None = None
    recipients: tuple[str, ...] = ()
    #: column -> why it may land un-pseudonymised. A column listed without a
    #: reason is a finding, not an exemption.
    raw_allowed: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Gdpr:
    controller: str = ""
    dpo: str = ""
    pseudonymise: str = "hmac"
    #: Regions the warehouse may sit in (Chapter V). EU/EEA by default; add an
    #: adequacy country explicitly, so a transfer is always a written decision.
    residency: tuple[str, ...] = ("EU", "EEA")
    destination_region: str = ""
    activities: dict[str, Activity] = field(default_factory=dict)

    def activity(self, resource: str) -> Activity | None:
        return self.activities.get(resource)


@dataclass(frozen=True)
class Provider:
    """One ICT third-party arrangement — a row of the Art. 28(3) register."""

    source: str
    provider: str = ""
    service: str = ""
    function: str = ""
    criticality: str = ""
    data_location: str = ""
    exit_strategy: str = ""
    contract: str = ""


@dataclass(frozen=True)
class Dora:
    entity: str = ""
    providers: dict[str, Provider] = field(default_factory=dict)
    rto_minutes: int = 240
    rpo_minutes: int = 1440
    #: An outage of a critical or important function longer than this is a
    #: *candidate* major incident. The final call needs criteria no pipeline can
    #: see (clients affected, economic impact) — see `pf.tools.dora`.
    major_after_minutes: int = 120
    request_max_attempts: int = 5
    request_backoff_factor: float = 1.0
    request_timeout: float = 60.0
    request_max_retry_delay: float = 300.0


def _read(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(doc, dict):
        raise ComplianceError(f"{path}: expected a mapping at the top level")
    return doc


def load_gdpr(project_dir: str | Path) -> Gdpr:
    doc = _read(Path(project_dir) / GDPR_FILE)
    acts: dict[str, Activity] = {}
    for name, a in (doc.get("activities") or {}).items():
        a = a or {}
        days = a.get("retention_days")
        acts[str(name)] = Activity(
            resource=str(name),
            purpose=str(a.get("purpose") or "").strip(),
            lawful_basis=str(a.get("lawful_basis") or "").strip(),
            retention_days=int(days) if days not in (None, "") else None,
            recipients=tuple(str(r) for r in a.get("recipients") or ()),
            raw_allowed={str(k): str(v or "").strip() for k, v in (a.get("raw_allowed") or {}).items()},
        )
    return Gdpr(
        controller=str(doc.get("controller") or "").strip(),
        dpo=str(doc.get("dpo") or "").strip(),
        pseudonymise=str(doc.get("pseudonymise") or "hmac").strip(),
        residency=tuple(str(r) for r in (doc.get("residency") or ("EU", "EEA"))),
        destination_region=str(doc.get("destination_region") or "").strip(),
        activities=acts,
    )


def load_dora(project_dir: str | Path) -> Dora:
    doc = _read(Path(project_dir) / DORA_FILE)
    res = doc.get("resilience") or {}
    inc = doc.get("incidents") or {}
    provs = {
        str(src): Provider(
            source=str(src),
            **{
                k: str((p or {}).get(k) or "").strip()
                for k in (
                    "provider",
                    "service",
                    "function",
                    "criticality",
                    "data_location",
                    "exit_strategy",
                    "contract",
                )
            },
        )
        for src, p in (doc.get("providers") or {}).items()
    }
    d = Dora()
    return Dora(
        entity=str(doc.get("entity") or "").strip(),
        providers=provs,
        rto_minutes=int(res.get("rto_minutes", d.rto_minutes)),
        rpo_minutes=int(res.get("rpo_minutes", d.rpo_minutes)),
        major_after_minutes=int(inc.get("major_after_minutes", d.major_after_minutes)),
        request_max_attempts=int(res.get("request_max_attempts", d.request_max_attempts)),
        request_backoff_factor=float(res.get("request_backoff_factor", d.request_backoff_factor)),
        request_timeout=float(res.get("request_timeout", d.request_timeout)),
        request_max_retry_delay=float(res.get("request_max_retry_delay", d.request_max_retry_delay)),
    )


@dataclass(frozen=True)
class Regimes:
    """Which regulations bind one project's runs, and what each declared."""

    group: str = ""
    project: str = ""
    root: Path | None = None
    project_dir: Path | None = None
    gdpr: Gdpr | None = None
    dora: Dora | None = None

    @property
    def any(self) -> bool:
        return self.gdpr is not None or self.dora is not None


def layout(project_dir: str | Path) -> Path | None:
    """The repo root above `groups/<g>/projects/<p>`, or None outside that shape."""
    d = Path(project_dir)
    if d.parent.name == "projects" and len(d.parents) >= 4 and d.parents[2].name == "groups":
        return d.parents[3]
    return None


def regimes_for(project_dir: str | Path, group: str, project: str, root: str | Path | None = None) -> Regimes:
    """Read the declarations whose tool is enabled for this project.

    The decision is `tools.yaml`, the same one every other tool consumer reads —
    not the presence of a YAML file, which outlives the tool that seeded it.
    """
    pdir = Path(project_dir)
    base = Path(root) if root else layout(pdir)
    if base is None:
        return Regimes(group=group, project=project, project_dir=pdir)
    from pf.tools.config import enabled_names

    on = set(enabled_names(base, group, project))
    return Regimes(
        group=group,
        project=project,
        root=base,
        project_dir=pdir,
        gdpr=load_gdpr(pdir) if "gdpr" in on else None,
        dora=load_dora(pdir) if "dora" in on else None,
    )


# -------------------------------------------------------- pseudonymisation --
def resolve_key() -> bytes:
    """The pseudonymisation key, or ComplianceError. Never logged, never returned
    in any message — only its length is ever reported."""
    raw = os.environ.get(KEY_ENV, "")
    if not raw:
        try:
            import dlt

            raw = str(dlt.secrets.get(KEY_SECRET) or "")
        except Exception:  # noqa: BLE001 — an unreadable provider is "no key"
            raw = ""
    key = raw.encode("utf-8")
    if not key:
        raise ComplianceError(
            f"GDPR pseudonymisation is on but no key is set. Put "
            f"`pseudonymisation_key` under `[gdpr]` in the project's "
            f".dlt/secrets.toml, or export {KEY_ENV}. The load was refused "
            f"rather than landing raw personal data."
        )
    if len(key) < MIN_KEY_BYTES:
        raise ComplianceError(
            f"GDPR pseudonymisation key is {len(key)} bytes; at least "
            f'{MIN_KEY_BYTES} are required (e.g. `python -c "import secrets; '
            f'print(secrets.token_urlsafe(48))"`).'
        )
    return key


def key_id(key: bytes) -> str:
    """Eight hex characters naming the key, so a rotation is visible in the data."""
    return hashlib.sha256(b"pf-gdpr-key-id\x00" + key).hexdigest()[:8]


def normalise(role: str, value: str) -> str:
    """The comparable form of an identifier, per role.

    Applied before hashing and again by the erasure lookup, so `Jane@X.com ` at
    ingest and `jane@x.com` in a subject request meet at the same pseudonym.
    """
    v = " ".join(str(value).split())
    if role == "pii_email":
        return v.lower()
    if role == "pii_phone":
        digits = "".join(ch for ch in v if ch.isdigit())
        return ("+" if v.startswith("+") else "") + digits
    return v.casefold()


def is_pseudonym(value: Any) -> bool:
    return isinstance(value, str) and bool(_PSEUDONYM.match(value))


def pseudonym(value: Any, role: str, key: bytes) -> Any:
    """`hmac256:<kid>:<hex>`; None and empty strings carry no identity and pass."""
    if value is None:
        return None
    s = str(value)
    if not s.strip() or is_pseudonym(s):
        return value
    mac = hmac.new(key, f"{role}\x1f{normalise(role, s)}".encode(), hashlib.sha256)
    return f"{PREFIX}:{key_id(key)}:{mac.hexdigest()}"


def _norm_ident(name: str) -> str:
    """dlt's default (snake_case) spelling of a column, so an annotation written
    against the warehouse column matches the source key it came from."""
    try:
        from dlt.common.normalizers.naming.snake_case import NamingConvention

        return NamingConvention().normalize_identifier(name)
    except Exception:  # noqa: BLE001
        return re.sub(r"[^0-9a-z_]+", "_", name.lower())


def pii_columns(annotation: Any, gdpr: Gdpr, pii_roles: set[str]) -> dict[str, str]:
    """column -> role for every PII column of this resource that must be handled.

    Columns listed under `raw_allowed` *with a reason* are left raw; one listed
    without a reason is still pseudonymised — an empty justification is not one.
    """
    act = gdpr.activity(annotation.resource)
    allowed = {c for c, why in (act.raw_allowed if act else {}).items() if why}
    return {c: r for c, r in annotation.roles.items() if r in pii_roles and c not in allowed}


class Pseudonymiser:
    """The dlt map step. Handles dict rows, pyarrow tables/batches and pandas frames.

    A class rather than a closure so a resource can be checked for one already
    attached, and so the step names itself in a traceback.
    """

    def __init__(self, columns: dict[str, str], mode: str, key: bytes | None) -> None:
        self.columns = dict(columns)
        self.mode = mode
        self.key = key
        self._by_norm = {_norm_ident(c): c for c in self.columns}
        self.fingerprint = (tuple(sorted(self.columns.items())), mode, key_id(key) if key else "")

    def _match(self, name: str) -> str | None:
        if name in self.columns:
            return name
        return self._by_norm.get(_norm_ident(name))

    def _value(self, value: Any, role: str) -> Any:
        return pseudonym(value, role, self.key) if self.mode == "hmac" else value

    def _dict(self, row: dict[str, Any]) -> dict[str, Any]:
        out = dict(row)
        for name in list(out):
            col = self._match(name)
            if col is None:
                continue
            if self.mode == "drop":
                out.pop(name)
            else:
                out[name] = self._value(out[name], self.columns[col])
        # Nested PII, flattened by dlt into `parent__child` columns.
        for col, role in self.columns.items():
            if "__" not in col:
                continue
            *path, leaf = col.split("__")
            node: Any = out
            for seg in path:
                node = next((node[k] for k in node if _norm_ident(k) == seg), None) if isinstance(node, dict) else None
            if isinstance(node, dict):
                for k in list(node):
                    if _norm_ident(k) == leaf:
                        if self.mode == "drop":
                            node.pop(k)
                        else:
                            node[k] = self._value(node[k], role)
        return out

    def _arrow(self, table: Any) -> Any:
        import pyarrow as pa

        for name in list(table.column_names):
            col = self._match(name)
            if col is None:
                continue
            if self.mode == "drop":
                table = table.drop_columns([name])
                continue
            i = table.column_names.index(name)
            vals = [self._value(v, self.columns[col]) for v in table.column(name).to_pylist()]
            arr = pa.array(vals, type=pa.string())
            if hasattr(table, "set_column"):
                table = table.set_column(i, name, arr)
            else:  # RecordBatch
                arrays = [arr if j == i else table.column(j) for j in range(table.num_columns)]
                table = pa.RecordBatch.from_arrays(arrays, names=table.column_names)
        return table

    def _frame(self, df: Any) -> Any:
        df = df.copy()
        for name in list(df.columns):
            col = self._match(str(name))
            if col is None:
                continue
            if self.mode == "drop":
                df = df.drop(columns=[name])
            else:
                role = self.columns[col]
                df[name] = df[name].map(lambda v, r=role: self._value(v, r))
        return df

    def __call__(self, item: Any) -> Any:
        if isinstance(item, dict):
            return self._dict(item)
        mod = type(item).__module__
        if mod.startswith("pyarrow"):
            return self._arrow(item)
        if mod.startswith("pandas"):
            return self._frame(item)
        return item


_MARK = "__pf_gdpr__"


def _resources(obj: Any) -> list[Any]:
    """The resources a run will extract: a source's, or the resource itself."""
    res = getattr(obj, "resources", None)
    if res is not None and hasattr(res, "values") and not hasattr(obj, "add_map"):
        return list(res.values())
    return [obj]


def _annotation_of(resource: Any) -> Any:
    ann = getattr(resource, "__pf_annotation__", None)
    if ann is None:
        from pf.ontology.annotate import registry

        ann = registry().get(getattr(resource, "name", ""))
    return ann


def prepare_source(source: Any, regimes: Regimes) -> list[str]:
    """Attach the pseudonymiser to every annotated resource that carries PII.

    Returns `resource.column` for each column handled, for the run summary.
    Raises ComplianceError — before extraction — when PII is present, the mode
    is `hmac`, and no usable key exists.
    """
    gdpr = regimes.gdpr
    if gdpr is None or gdpr.pseudonymise == "none":
        return []
    if gdpr.pseudonymise not in PSEUDONYMISE_MODES:
        raise ComplianceError(
            f"gdpr.yaml: pseudonymise must be one of {', '.join(PSEUDONYMISE_MODES)}, not {gdpr.pseudonymise!r}"
        )
    from pf.ontology.model import load_ontology

    roles = load_ontology().pii_roles()
    handled: list[str] = []
    key: bytes | None = None
    for res in _resources(source):
        ann = _annotation_of(res)
        if ann is None:
            continue
        cols = pii_columns(ann, gdpr, roles)
        if not cols:
            continue
        if gdpr.pseudonymise == "hmac" and key is None:
            key = resolve_key()
        step = Pseudonymiser(cols, gdpr.pseudonymise, key)
        if getattr(res, _MARK, None) != step.fingerprint:
            res.add_map(step)
            setattr(res, _MARK, step.fingerprint)
        handled.extend(f"{ann.resource}.{c}" for c in sorted(cols))
    return handled


# ------------------------------------------------------------- environment --
def dlt_settings(regimes: Regimes) -> dict[str, str]:
    """dlt configuration the declared regimes require, as environment variables.

    Names are dlt's `SECTION__KEY` spelling; `test_dlt_config_keys_exist` checks
    each against the dlt source pinned under `vendor/dlt`, so an upstream rename
    fails a build instead of silently switching an obligation off.
    """
    env: dict[str, str] = {}
    if regimes.gdpr is not None:
        env["LOAD__DELETE_COMPLETED_JOBS"] = "true"
        # Safe here because each project's writes are serialised (one writer
        # pool per project, one write window per file): dlt's warning is about
        # pipelines *sharing* staging tables mid-merge, which cannot happen.
        env["LOAD__TRUNCATE_STAGING_DATASET"] = "true"
    if regimes.dora is not None:
        d = regimes.dora
        env["RUNTIME__REQUEST_MAX_ATTEMPTS"] = str(d.request_max_attempts)
        env["RUNTIME__REQUEST_BACKOFF_FACTOR"] = str(d.request_backoff_factor)
        env["RUNTIME__REQUEST_TIMEOUT"] = str(d.request_timeout)
        env["RUNTIME__REQUEST_MAX_RETRY_DELAY"] = str(d.request_max_retry_delay)
        env["LOAD__RAISE_ON_FAILED_JOBS"] = "true"
    return env


@contextmanager
def dlt_environment(regimes: Regimes) -> Iterator[dict[str, str]]:
    """Set `dlt_settings` for the duration of one run, then restore exactly."""
    env = dlt_settings(regimes)
    saved = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        yield env
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


# ----------------------------------------------------------------- records --
def record_run(
    regimes: Regimes, *, pipeline: str, status: str, rows: int, started: float, error: BaseException | None = None
) -> None:
    """One `pipeline_runs` row per dlt run, for DORA's incident register.

    Under GDPR the message is the exception *type* only: a destination error
    can quote the row it refused, and the run log is not an erasure target.
    """
    if regimes.dora is None or regimes.root is None:
        return
    from pf import obs

    msg = ""
    if error is not None:
        msg = type(error).__name__
        if regimes.gdpr is None:
            msg += f": {str(error).splitlines()[0][:300] if str(error) else ''}"
    # The record must never fail the load it describes.
    with suppress(Exception):
        obs.record_pipeline_run(
            group=regimes.group,
            project=regimes.project,
            kind="dlt",
            name=pipeline,
            status=status,
            rows=rows,
            duration_ms=int((time.monotonic() - started) * 1000),
            message=msg,
            root=regimes.root,
        )

