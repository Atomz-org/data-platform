"""Data in through dlt, transformation through dbt — and the places that are not.

Every governance property this platform claims about a load is a property of
`pf.runtime.dlt_runtime.run_source`: the schema contract, the write window,
annotation export, GDPR pseudonymisation, DORA retries and run records. Every
property it claims about a transformation is a property of the dbt project:
lineage, tests, blast radius, the semantic layer. Code that writes rows any
other way is invisible to all of it at once, which is why this is a scan of
the project tree rather than a rule in a skill.

Three findings:

    dlt-bypassed           `dlt.pipeline(` built by hand — it runs dlt, but
                           none of the platform's handling around it
    ingest-outside-dlt     rows written to a warehouse by INSERT, COPY,
                           `to_sql` and the like, from Python
    transform-outside-dbt  CREATE TABLE/VIEW, MERGE or UPDATE outside the dbt
                           project — a model with no lineage and no tests

A line or file may carry `# pf: engine-exempt <reason>` (`-- pf: ...` in SQL).
The reason is the mechanism: it turns "we forgot" into "we decided", the same
trade `contracts/annotations.yaml`'s `unmodelled:` makes for tables.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

#: Directories that are someone else's code, generated output or data.
SKIP_DIRS = frozenset(
    {
        ".venv",
        "venv",
        "node_modules",
        "target",
        "target-base",
        "dbt_packages",
        "logs",
        "data",
        "__pycache__",
        ".git",
        ".dlt",
        "tests",
        "test",
    }
)

_EXEMPT = re.compile(r"(#|--)\s*pf:\s*engine-exempt\s+\S")
_DLT_PIPELINE = re.compile(r"\bdlt\.pipeline\s*\(")
_PY_LOAD = re.compile(
    r"\.to_sql\s*\(|\.executemany\s*\(|\bINSERT\s+(OR\s+\w+\s+)?INTO\b|\bCOPY\s+\S+\s+FROM\b", re.IGNORECASE
)
_TRANSFORM = re.compile(
    r"\bCREATE\s+(OR\s+REPLACE\s+)?(TEMP(ORARY)?\s+)?(TABLE|VIEW)\b|\bMERGE\s+INTO\b"
    r"|\bUPDATE\s+\S+\s+SET\b",
    re.IGNORECASE,
)

_ADVICE = {
    "dlt-bypassed": "run it through pf.runtime.dlt_runtime.run_source (an annotated "
    "resource under src/<module>/sources/ is picked up automatically)",
    "ingest-outside-dlt": "make it a dlt resource; dlt owns the write",
    "transform-outside-dbt": "make it a dbt model under transform/models/",
}


@dataclass(frozen=True)
class Finding:
    kind: str
    path: str
    line: int
    text: str

    @property
    def advice(self) -> str:
        return _ADVICE[self.kind]

    def __str__(self) -> str:
        return f"{self.path}:{self.line}  {self.kind}  {self.text.strip()[:100]}"


def _files(project_dir: Path) -> Iterator[Path]:
    for p in sorted(project_dir.rglob("*")):
        rel = p.relative_to(project_dir).parts
        if not p.is_file() or any(part in SKIP_DIRS for part in rel[:-1]):
            continue
        # Anything under transform/ is dbt's, Python models included.
        if p.suffix in (".py", ".sql") and rel[0] != "transform":
            yield p


def _strings_and_code(src: str) -> list[tuple[int, str]]:
    """Lines with comments dropped. Docstrings are kept: SQL lives in strings."""
    out = []
    for i, line in enumerate(src.splitlines(), 1):
        code = line.split("#", 1)[0] if not line.lstrip().startswith(("'", '"')) else line
        out.append((i, code))
    return out


def scan_project(project_dir: str | Path) -> list[Finding]:
    """Every write in this project that does not go through dlt or dbt."""
    d = Path(project_dir)
    out: list[Finding] = []
    for f in _files(d):
        try:
            src = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if _EXEMPT.search(src.split("\n", 1)[0]):
            continue
        rel = str(f.relative_to(d))
        raw = src.splitlines()
        if f.suffix == ".sql":
            for i, line in enumerate(raw, 1):
                if _TRANSFORM.search(line.split("--", 1)[0]) and not _EXEMPT.search(line):
                    out.append(Finding("transform-outside-dbt", rel, i, line))
            continue
        for i, code in _strings_and_code(src):
            if _EXEMPT.search(raw[i - 1]):
                continue
            if _DLT_PIPELINE.search(code):
                out.append(Finding("dlt-bypassed", rel, i, raw[i - 1]))
            elif _PY_LOAD.search(code):
                out.append(Finding("ingest-outside-dlt", rel, i, raw[i - 1]))
            elif _TRANSFORM.search(code):
                out.append(Finding("transform-outside-dbt", rel, i, raw[i - 1]))
    return out
