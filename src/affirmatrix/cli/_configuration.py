"""The config noun: show what a case reads, and open the local layer of this machine.

``config show`` prints the namespace, the roles, each input with its location, and
which input each kind of record comes from. ``config locate`` writes the local
layer with an open entry for each declared input, so that a person only has to fill
in the paths. Neither reads an input.
"""

from __future__ import annotations

import argparse

from affirmatrix.case import AffirmationStore
from affirmatrix.cli import _outcome
from affirmatrix.config import LOCAL_FILE, Config, InputKind
from affirmatrix.satisfaction import RulesSource

_BEHIND = {InputKind.DOCS_BUILD: "built from", InputKind.VERIFICATION_RUN: "tested"}


def handle_show(args: argparse.Namespace, config: Config, store: AffirmationStore) -> int:
    """Report the configuration of the case on this machine.

    :implements: SEG-SREQ-423
    :implements: SEG-SREQ-532
    """
    rules = _rules_file(config)
    report = {
        "namespace": config.namespace,
        "roles": None if config.roles is None else sorted(config.roles),
        "inputs": {
            one.name: {
                "kind": str(one.kind),
                "repositories": list(one.repositories),
                "location": _shown(config, one.name),
            }
            for one in config.inputs.values()
        },
        "records": {kind: list(names) for kind, names in config.locators.by_kind().items()},
        "rules": {
            "source": str(RulesSource.CASE if rules else RulesSource.AFFIRMATRIX),
            "file": rules,
        },
    }
    if args.json:
        _outcome.render_json(report)
        return _outcome.exit_for(_outcome.POSITIVE)
    print(f"case: {config.case}")
    print(f"namespace: {config.namespace}")
    print(f"roles: {'any' if config.roles is None else ', '.join(sorted(config.roles))}")
    print(f"inputs:{'' if config.inputs else ' none'}")
    for one in config.inputs.values():
        behind = (
            f", {_BEHIND[one.kind]} {', '.join(one.repositories)}" if one.kind in _BEHIND else ""
        )
        print(f"  {one.name} ({one.kind}{behind}): {_shown(config, one.name) or 'no location'}")
    print("records:")
    for kind, names in config.locators.by_kind().items():
        print(f"  {kind}: {', '.join(names) or 'none'}")
    print(f"rules: {rules or 'those of affirmatrix'}")
    return _outcome.exit_for(_outcome.POSITIVE)


def _rules_file(config: Config) -> str | None:
    """The file of rules that the case names, as a path from its folder if it has one."""
    file = config.verdict_rules
    if file is None:
        return None
    inside = file.relative_to(config.case) if file.is_relative_to(config.case) else file
    return inside.as_posix()


def handle_locate(args: argparse.Namespace, config: Config, store: AffirmationStore) -> int:
    """Write the local layer with an open entry for each input it does not hold.

    :implements: SEG-SREQ-416
    :implements: SEG-SREQ-417
    """
    added = store.open_local_layer(config.inputs)
    path = config.case / LOCAL_FILE
    if not added:
        print(f"{path} holds every input already")
        return _outcome.exit_for(_outcome.POSITIVE)
    print(f"wrote {path}. Fill in the location of:")
    for name in added:
        print(f"  {name} ({config.inputs[name].kind})")
    return _outcome.exit_for(_outcome.POSITIVE)


def _shown(config: Config, name: str) -> str | None:
    location = config.location(name)
    return None if location is None else str(location)


__all__ = ["handle_locate", "handle_show"]
