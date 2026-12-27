"""One of the two documents of the journey: the needs."""

project = "Water heater: needs"
version = "1"
extensions = ["sphinx_needs"]
needs_types = [
    dict(directive=name, title=name, prefix="", color="#fff", style="node")
    for name in ("userneed", "requirement")
]
needs_links = {"refines": {"incoming": "is refined by", "outgoing": "refines"}}
needs_id_regex = "^[A-Z0-9-]+$"
needs_reproducible_json = True
