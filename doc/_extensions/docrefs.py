"""Registry-driven cross-document wiring (cygnus pattern, simplified).

Loads ``doc/documents.yaml`` and derives, for one document, everything that
refers to the *other* documents: intersphinx mappings, sphinx-needs external
needs, and the cross-document navigation groups. The indices (every
document's ``objects.inv`` and ``needs.json``, in the deploy tree's layout) are
read from ``$AFFIRMATRIX_DOC_DEPLOY``. The ``python -m doc`` driver sets it to
a copy of the deploy tree's indices, taken before each stage; without it,
cross-document references degrade gracefully to nothing so a single document
still builds standalone.

As an extension, the module also drops the needs of other documents that an earlier build
stored, so that a repeated build shows the same as a clean one.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import yaml
from sphinx.application import Sphinx
from sphinx.environment import BuildEnvironment
from sphinx_needs.data import SphinxNeedsData


def load(registry_path: str | Path) -> dict:
    with open(registry_path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _deploy_dir() -> Path | None:
    value = os.environ.get("AFFIRMATRIX_DOC_DEPLOY")
    return Path(value) if value else None


def _base_url(registry: dict) -> str:
    return os.environ.get("DOC_BASE_URL", registry.get("base_url", "")).rstrip("/")


def _others(registry: dict, me: str) -> list[dict]:
    return [d for d in registry["documents"] if d["id"] != me]


def intersphinx_for(registry: dict, me: str) -> dict:
    """intersphinx_mapping entries for every other document with a local inventory."""
    deploy = _deploy_dir()
    if deploy is None:
        return {}
    mapping = {}
    for doc in _others(registry, me):
        inv = deploy / doc["id"] / "html" / "objects.inv"
        if inv.is_file():
            url = f"{_base_url(registry)}/{doc['id']}/html"
            mapping[doc["prefix"]] = (url, str(inv))
    return mapping


def external_needs_for(registry: dict, me: str) -> list[dict]:
    """needs_external_needs entries for every other document that exports needs."""
    deploy = _deploy_dir()
    if deploy is None:
        return []
    entries = []
    for doc in _others(registry, me):
        if not doc.get("needs"):
            continue
        needs_json = deploy / doc["id"] / "html" / "needs.json"
        if needs_json.is_file():
            # No id_prefix: needs share one global ID namespace across the
            # federation (the SEG-SYS-/SEG-SREQ-/SEG-TS- conventions keep it
            # collision-free), so cross-document links use native IDs.
            entries.append(
                {
                    "base_url": f"{_base_url(registry)}/{doc['id']}/html",
                    "json_path": str(needs_json),
                }
            )
    return entries


def need_digest(registry: dict, me: str) -> str:
    """One digest over what the pages show of the needs in the other documents.

    This is the page, the title and the links of each need. Sphinx does not see that they
    changed, and would keep the old links in a page that did not change itself. With this
    digest in ``html_context``, it writes all pages again, and only then.
    """
    digest = hashlib.sha256()
    for entry in external_needs_for(registry, me):
        for need_id, need in sorted(_needs(entry["json_path"]).items()):
            links = {
                name: value
                for name, value in need.items()
                if isinstance(value, list) and value and not name.endswith("_back")
            }
            shown = [need_id, need["docname"], need["title"], links]
            digest.update(json.dumps(shown, sort_keys=True).encode("utf-8"))
    return digest.hexdigest()


def _forget_external_needs(app: Sphinx, env: BuildEnvironment, docnames: list[str]) -> None:
    """Drop the needs of other documents that the build before stored.

    sphinx-needs reads all of them again after this. By itself it replaces a stored need, but
    it keeps one that the other document does not have any more.
    """
    data = SphinxNeedsData(env)
    stored = data.get_needs_mutable()
    for need_id in [name for name, need in stored.items() if need["is_external"]]:
        data.remove_need(need_id)


def setup(app: Sphinx) -> dict:
    # Before sphinx-needs reads the needs of the other documents (priority 500).
    app.connect("env-before-read-docs", _forget_external_needs, priority=400)
    return {"version": "1", "parallel_read_safe": True, "parallel_write_safe": True}


def exported_needs(document: str) -> dict | None:
    """The needs that a document exported in the build before, or ``None`` without one."""
    deploy = _deploy_dir()
    path = deploy / document / "html" / "needs.json" if deploy else None
    return _needs(path) if path and path.is_file() else None


def _needs(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        exported = json.load(fh)
    return exported["versions"][exported["current_version"]]["needs"]


def nav_groups(registry: dict, me: str) -> list[dict]:
    """Cross-document navigation: one entry per group, documents in registry order."""
    base = _base_url(registry)
    groups = []
    for group in registry.get("groups", []):
        links = [
            {"label": d["title"], "href": f"{base}/{d['id']}/html/", "current": d["id"] == me}
            for d in registry["documents"]
            if d.get("group") == group["id"]
        ]
        if links:
            groups.append({"title": group["title"], "links": links})
    return groups
