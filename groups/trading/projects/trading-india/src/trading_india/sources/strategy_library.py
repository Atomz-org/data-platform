"""The strategy library as data: published-research cards and the desk's registry.

Two resources:

* `strategy_cards` parses the vendored awesome-claude-trading strategy cards
  (`vendor/awesome-claude-trading/strategies/<asset_class>/<slug>.md`): idea,
  rationale, rules, data needs, failure modes and the original paper. The
  vendor tree is read-only; this resource only reads it. When the submodule is
  not checked out it lands nothing and says so, rather than inventing cards.
* `strategy_registry` lands what this desk has actually implemented
  (`trading_india.strategies.library`), each linked to the card it implements.

The pair is what lets the semantic layer answer "which published ideas have we
built, and how did they do", and what the research loop's proposer reads to
find ideas nobody has implemented yet.
"""

from __future__ import annotations

import logging
import re
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import dlt

from trading_india import catalog
from trading_india._compat import annotate

log = logging.getLogger(__name__)

UPSTREAM = "awesome-claude-trading"
SECTION_KEYS = {
    "idea": "idea",
    "why": "rationale",
    "rules": "rules",
    "data you need": "data_needed",
    "how it fails": "failure_modes",
    "original research": "reference",
}


def cards_root() -> Path:
    return catalog.VENDOR_DIR / UPSTREAM / "strategies"


def _upstream_commit(root: Path) -> str:
    try:
        return subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], check=True,
                              capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def _clean(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)  # links -> their text
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def parse_card(path: Path, root: Path) -> dict[str, Any] | None:
    """One card as a row, or None if the file is not a strategy card."""
    text = path.read_text(encoding="utf-8")
    title = next((ln[2:].strip() for ln in text.splitlines() if ln.startswith("# ")), "")
    if not title or path.name.lower() == "readme.md":
        return None
    tagline = re.search(r"^>\s*\*\*(.+?)\*\*", text, re.M)
    row: dict[str, Any] = {
        "card_id": f"{path.parent.name}/{path.stem}",
        "asset_class": path.parent.name,
        "title": title,
        "tagline": tagline.group(1).strip() if tagline else "",
        "level": "", "holding_period": "", "markets": "",
        "source_repo": UPSTREAM,
        "source_path": str(path.relative_to(root.parent.parent)),
    }
    table = re.search(r"^\|\s*Level\s*\|.*\n\|[-| ]+\|\n\|(.+)\|", text, re.M)
    if table:
        cells = [c.strip() for c in table.group(1).split("|")]
        level = re.sub(r"[^\w ]", "", cells[0]).strip() if cells else ""
        row.update(level=level, holding_period=cells[1] if len(cells) > 1 else "",
                   markets=cells[2] if len(cells) > 2 else "")
    for key in SECTION_KEYS.values():
        row[key] = ""
    for block in re.split(r"^## ", text, flags=re.M)[1:]:
        head, _, body = block.partition("\n")
        h = head.lower()
        for needle, key in SECTION_KEYS.items():
            if needle in h and not row[key]:
                row[key] = _clean(body.split("\n<sub>")[0])
    return row


@dlt.resource(name="strategy_cards", write_disposition="replace", primary_key="card_id")
@annotate(
    source="strategy_library",
    concept="StrategyCard",
    grain="one published strategy idea",
    description="Strategy cards from the vendored awesome-claude-trading library: the idea, "
                "its economic rationale, rules, failure modes and the original paper.",
    roles={
        "card_id": "natural_key",
        "asset_class": "status_enum",
        "title": "free_text",
        "tagline": "free_text",
        "level": "status_enum",
        "holding_period": "status_enum",
        "markets": "free_text",
        "idea": "free_text",
        "rationale": "free_text",
        "rules": "free_text",
        "data_needed": "free_text",
        "failure_modes": "free_text",
        "reference": "free_text",
        "source_repo": "status_enum",
        "source_path": "free_text",
        "source_commit": "free_text",
    },
)
def strategy_cards() -> Iterator[dict[str, Any]]:
    root = cards_root()
    if not root.is_dir():
        log.warning("vendor/%s is not checked out: no strategy cards landed "
                    "(git submodule update --init vendor/%s)", UPSTREAM, UPSTREAM)
        return
    commit = _upstream_commit(root)
    for path in sorted(root.glob("*/*.md")):
        row = parse_card(path, root)
        if row:
            yield {**row, "source_commit": commit}


@dlt.resource(name="strategy_registry", write_disposition="replace", primary_key="strategy_id")
@annotate(
    source="strategy_library",
    concept="Strategy",
    grain="one implemented strategy",
    description="Strategies this desk has implemented, with hypothesis, mechanism, paper, "
                "rebalance frequency and whether they need F&O (shorting) to trade.",
    roles={
        "strategy_id": "natural_key",
        "family": "status_enum",
        "title": "free_text",
        "hypothesis": "free_text",
        "rationale": "free_text",
        "reference": "free_text",
        "card_id": "foreign_key",
        "rebalance": "status_enum",
        "requires_fno": "flag",
        "revision": "quantity",
        "features": "free_text",
    },
    links={"card_id": "StrategyCard"},
)
def strategy_registry() -> Iterator[dict[str, Any]]:
    from trading_india.strategies.library import REGISTRY

    for s in REGISTRY.values():
        yield {
            "strategy_id": s.strategy_id, "family": s.family, "title": s.title,
            "hypothesis": s.hypothesis, "rationale": s.rationale, "reference": s.reference,
            "card_id": s.card_id or None, "rebalance": s.rebalance,
            "requires_fno": s.requires_fno, "revision": s.revision,
            "features": ",".join(s.features),
        }


@dlt.source(name="strategy_library")
def strategy_library_source():
    return strategy_cards, strategy_registry
