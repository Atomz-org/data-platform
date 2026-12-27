"""One decorator, two homes.

Inside Atomz-org/data-platform the ontology decorator is `pf.ontology.annotate`:
it puts `x-` hints on the dlt resource and records the annotation in pf's
registry, which `pf seed` exports to `contracts/annotations.yaml` and `pf kg
build` reads. Standalone, `pf` is not installed, so this module provides the same
signature, the same `x-` hints and the same export format.

Every source in this project imports `annotate` from here and never from `pf`
directly. That is the whole integration seam for ingestion: the code is identical
in both repositories, and which implementation runs is decided by what is
importable (integration/data-platform/README.md).
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TypeVar

import yaml

T = TypeVar("T")

X_CLASS = "x-ontology-class"
X_ROLE = "x-role"
X_LINKS = "x-links-to"
X_DESC = "x-business-description"

#: The annotations file format version. data-platform writes its ontology version
#: here (2 at the time of writing); kept equal so its loader accepts our export.
CONTRACT_VERSION = 2

try:  # pragma: no cover - exercised only inside data-platform
    from pf.ontology.annotate import annotate as _pf_annotate
    from pf.ontology.annotate import registry as _pf_registry

    HAS_PF = True
except ImportError:  # standalone
    _pf_annotate = None
    _pf_registry = None
    HAS_PF = False


@dataclass
class Annotation:
    resource: str
    concept: str
    source: str = ""
    roles: dict[str, str] = field(default_factory=dict)
    rename: dict[str, str] = field(default_factory=dict)
    links: dict[str, str] = field(default_factory=dict)
    description: str = ""
    grain: str = ""
    currency: str = ""

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "resource": self.resource,
            "concept": self.concept,
            "source": self.source,
            "roles": dict(self.roles),
            "rename": dict(self.rename),
            "links": dict(self.links),
            "description": self.description,
            "grain": self.grain,
        }
        if self.currency:
            out["currency"] = self.currency
        return out


_REGISTRY: dict[str, Annotation] = {}


def annotate(
    *,
    concept: str,
    source: str = "raw",
    roles: dict[str, str] | None = None,
    rename: dict[str, str] | None = None,
    links: dict[str, str] | None = None,
    description: str = "",
    grain: str = "",
    currency: str = "",
) -> Callable[[T], T]:
    """Attach ontology meaning to a dlt resource (signature of `pf.ontology.annotate`)."""
    roles = dict(roles or {})
    rename = dict(rename or {})
    links = dict(links or {})

    def wrap(resource: T) -> T:
        name = getattr(resource, "name", None) or getattr(resource, "__name__", "unknown")
        ann = Annotation(resource=name, concept=concept, source=source, roles=roles,
                         rename=rename, links=links, description=description,
                         grain=grain, currency=currency)
        _REGISTRY[name] = ann
        if _pf_annotate is not None:  # pragma: no cover - data-platform path
            kwargs: dict[str, Any] = dict(concept=concept, source=source, roles=roles,
                                          rename=rename, links=links,
                                          description=description, grain=grain)
            if currency:
                kwargs["currency"] = currency
            return _pf_annotate(**kwargs)(resource)

        columns: dict[str, dict[str, Any]] = {}
        for col, role in roles.items():
            columns.setdefault(col, {})[X_ROLE] = role
        for col, target in links.items():
            columns.setdefault(col, {})[X_LINKS] = target
        apply_hints = getattr(resource, "apply_hints", None)
        if callable(apply_hints):
            with suppress(TypeError, ValueError):
                apply_hints(columns=columns)
        resource.__pf_annotation__ = ann  # type: ignore[attr-defined]
        return resource

    return wrap


def registry() -> dict[str, Annotation]:
    """Every annotation registered in this process, by resource name."""
    return dict(_REGISTRY)


def export_annotations(path: str | Path) -> Path:
    """Write the registry as `contracts/annotations.yaml` (data-platform's format)."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": CONTRACT_VERSION,
        "resources": [a.to_dict() for a in sorted(_REGISTRY.values(), key=lambda a: a.resource)],
    }
    out.write_text(yaml.safe_dump(payload, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out


def load_annotations(path: str | Path) -> list[Annotation]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return [Annotation(**r) for r in data.get("resources", [])]
