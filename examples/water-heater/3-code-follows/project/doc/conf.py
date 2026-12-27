project = "Water heater"
extensions = ["sphinx_needs"]


def need_type(directive, title, prefix):
    return dict(directive=directive, title=title, prefix=prefix, color="#fff", style="node")


needs_types = [
    need_type("userneed", "User Need", "WH-NEED-"),
    need_type("requirement", "Requirement", "WH-REQ-"),
    need_type("impl", "Implementation", "IMPL-"),
    need_type("test_case", "Test Case", "TC_"),
]
needs_links = {
    name: {"incoming": f"{name} back", "outgoing": name}
    for name in ("refines", "satisfies", "verifies")
}
needs_fields = {name: {"schema": {"type": "string"}} for name in ("suite", "test_function")}
needs_id_regex = "^[A-Za-z0-9_-]+$"
needs_build_json = True
needs_reproducible_json = True
