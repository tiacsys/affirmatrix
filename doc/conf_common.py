"""Shared Sphinx configuration for all affirmatrix documents (cygnus pattern).

Each document's conf.py is a thin shim calling :func:`configure` with its own
directory. The only per-document values are derived from that directory unless
overridden. All cross-document wiring comes from ``documents.yaml`` via the
``docrefs`` helper — nothing per-document is hardcoded here.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

DOC_ROOT = Path(__file__).resolve().parent

sys.path.insert(0, str(DOC_ROOT / "_extensions"))

import docrefs  # noqa: E402
from need_layouts import need_layout  # noqa: E402


def configure(namespace: dict, doc_dir: str | Path, project: str | None = None) -> None:
    """Populate a document conf.py's globals with the shared configuration."""
    doc_dir = Path(doc_dir).resolve()
    folder = doc_dir.name
    if project is None:
        project = "affirmatrix — " + folder.replace("-", " ").title()

    registry = docrefs.load(DOC_ROOT / "documents.yaml")

    namespace.update(
        project=project,
        author="the affirmatrix project",
        copyright="2026, The affirmatrix contributors",
        # Document version: exported into needs.json (current_version), which
        # needs_external_needs requires. Placeholder until scoped git-tag
        # version resolution (documents.yaml `version_scope`) is wired in.
        version="0.0.1",
        release="0.0.1.dev0",
        extensions=[
            "sphinx.ext.intersphinx",
            "sphinx_needs",
            "sphinx_rtd_dark_mode",  # RTD theme + light/dark switcher (firmhold)
            "need_cards",  # colors of the need cards, and the preview of a link
            "docrefs",  # no need of another document stays from an earlier build
            "commands",  # the role :cmd: for a command of affirmatrix
        ],
        exclude_patterns=["_build"],
        # -- sphinx-needs: shared typed-needs configuration -------------------
        needs_from_toml=os.path.relpath(DOC_ROOT / "needs_config.toml", doc_dir),
        needs_schema_definitions_from_json=str(DOC_ROOT / "schemas.json"),
        needs_build_json=True,
        needs_reproducible_json=True,
        # The fields of a card and their labels. The report has a result, and it and the
        # test specification have the name of the test.
        needs_layouts={"zdocs_card": need_layout([("nodeid", "test"), ("result", "result")])},
        needs_default_layout="zdocs_card",
        # -- cross-document wiring, derived from the registry ------------------
        intersphinx_mapping=docrefs.intersphinx_for(registry, folder),
        needs_external_needs=docrefs.external_needs_for(registry, folder),
        html_context={
            "reference_groups": docrefs.nav_groups(registry, folder),
            "need_digest": docrefs.need_digest(registry, folder),
        },
        html_theme="sphinx_rtd_theme",
        html_theme_options={"logo_only": False, "navigation_depth": 2},
        html_static_path=[str(DOC_ROOT / "_static")],
        html_css_files=["zdocs-needs.css", "affirmatrix.css"],
        html_logo=str(DOC_ROOT / "images" / "affirmatrix-logo-small.png"),
        # sphinx_rtd_dark_mode: start light, toggle lives in the sidebar
        default_dark_mode=False,
        templates_path=[str(DOC_ROOT / "_templates")],
    )
