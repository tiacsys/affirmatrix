"""One of the two documents of the journey: the requirements."""

from pathlib import Path

project = "Water heater: requirements"
version = "1"
extensions = ["sphinx_needs"]
needs_types = [
    dict(directive=name, title=name, prefix="", color="#fff", style="node")
    for name in ("userneed", "requirement")
]
needs_links = {"refines": {"incoming": "is refined by", "outgoing": "refines"}}
needs_id_regex = "^[A-Z0-9-]+$"
needs_reproducible_json = True

# The needs of the other document, from its build beside the project.
_BUILD = Path(__file__).resolve().parents[3] / "generated"
needs_external_needs = [
    {"base_url": "../needs", "json_path": str(_BUILD / "needs" / "needs.json")},
]
