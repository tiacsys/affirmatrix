"""The command-line interface — a thin layer over the library.

``affirmatrix <noun> <verb>`` (SEG-SYS-010), configuration from
``affirmatrix.yaml``. The engine is a library with a clean programmatic core
and no logic buried in command handlers, so a later interface — a web API, a
review UI, a terminal UI — is another thin adapter over the same core rather
than a second implementation of the same rules.

Nineteen commands over five nouns: ``case init|check|sync|refresh|remove|rechain|upgrade``,
``graph check|status``, ``node show``, ``edge show|affirm|withdraw``,
``proof check|generate|show|verify``. Every
verb's outcome is the library's alone to decide (SEG-SREQ-068); this package
renders that outcome and does no judgement of its own. One shared outcome
vocabulary (:mod:`affirmatrix.cli._outcome`), one edge selection grammar
(:mod:`affirmatrix.cli._selector`), one judgement-inputs resolver
(:mod:`affirmatrix.cli._judgement`), one place that decides about colours
(:mod:`affirmatrix.cli._colour`), and one module per noun. The one module
that runs git is :mod:`affirmatrix.cli._repository`, and its description lists
each read. It never writes. One read finds the commit that recorded a review
event. ``edge show`` reports the facts of that commit for every edge that has a last affirmation
(:mod:`affirmatrix.cli._provenance`).

Iteration-0 backlog item B19.
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from affirmatrix import config as _config
from affirmatrix import proof
from affirmatrix.case import AffirmationStore, AffirmationStoreError
from affirmatrix.cli import (
    _builds,
    _case,
    _configuration,
    _edge,
    _graph,
    _judgement,
    _node,
    _outcome,
    _proof,
    _upgrade,
)


def main(argv: Sequence[str] | None = None) -> int:
    """Parse arguments, dispatch to the named verb's handler, and return its exit status.

    :implements: SEG-SREQ-068
    :implements: SEG-SREQ-211

    The one place a noun/verb pair resolves to a handler and the handler is
    called; nothing here judges anything the library did not already decide.
    The global option ``--case`` is read before the case is opened; a verb's own
    options are its module's to add.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.version:
        print(f"affirmatrix {_version()}")
        return _outcome.exit_for(_outcome.POSITIVE)
    handler = getattr(args, "handler", None)
    if handler is None:
        parser.print_help()
        return _outcome.exit_for(_outcome.INDETERMINATE)
    case = Path(getattr(args, "case", None) or _config.DEFAULT_CASE)
    try:
        given = _judgement.given_locations(getattr(args, "input", ()))
        resolved_config = _load(case, given, required=args.needs_configuration)
    except (_config.ConfigError, _judgement.JudgementError, AffirmationStoreError) as error:
        _outcome.render_refusal(str(error), as_json=getattr(args, "json", False))
        return _outcome.exit_for(_outcome.INDETERMINATE)
    store = (
        AffirmationStore(root=case)
        if resolved_config is None
        else AffirmationStore(root=case, namespace=resolved_config.namespace)
    )
    try:
        return handler(args, resolved_config, store)
    except (_judgement.JudgementError, AffirmationStoreError) as error:
        _outcome.render_refusal(str(error), as_json=getattr(args, "json", False))
        return _outcome.exit_for(_outcome.INDETERMINATE)


def _load(case: Path, given: Mapping[str, Path], *, required: bool) -> _config.Config | None:
    """The configuration of the case, or ``None`` where a verb can do without one.

    :implements: SEG-SREQ-400

    A location the operator gives needs the declaration of its input, so it makes
    the configuration necessary for every verb.
    """
    try:
        return _config.load(case, given=given)
    except _config.MissingConfiguration:
        if required or given:
            # An old case has no configuration, and to add one would not make it readable.
            AffirmationStore(root=case).refuse_former_format()
            raise
        return None


class _Parser(argparse.ArgumentParser):
    """A parser whose help and messages have no colours. Each subparser gets this class.

    :implements: SEG-SREQ-564

    From version 3.14, Python colours them by itself. No option of the constructor is
    common to all versions, so the attribute is set.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.color = False


def _global_options() -> argparse.ArgumentParser:
    """``--case`` as a parent every leaf subparser shares.

    Registered on the top parser and every noun and verb subparser, so both
    ``affirmatrix --case X case init`` and ``affirmatrix case init --case X``
    work — an operator should not have to remember which side of the noun a
    global option belongs on. ``default=SUPPRESS`` at every level is load
    bearing: without it, a deeper subparser's own default (unset) would
    overwrite a value the outer parser already read, since each level's
    ``parse_args`` re-applies its own defaults to the shared namespace in
    turn. With it, a level only touches the namespace when the operator
    actually gave the flag at that level.
    """
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument(
        "--case",
        default=argparse.SUPPRESS,
        help="the case root (default ./case)",
    )
    return parent


def build_parser() -> argparse.ArgumentParser:
    """The parser of the command line, with every noun and verb."""
    globals_ = _global_options()
    parser = _Parser(prog="affirmatrix", parents=[globals_])
    parser.add_argument("--version", action="store_true", help="print the version and exit")
    parser.set_defaults(needs_configuration=True)
    nouns = parser.add_subparsers(dest="noun")

    case_parser = nouns.add_parser("case", parents=[globals_])
    case_verbs = case_parser.add_subparsers(dest="verb")

    init_verb = case_verbs.add_parser("init", parents=[globals_])
    _case.add_init_arguments(init_verb)
    init_verb.set_defaults(handler=_case.handle_init, json=False, needs_configuration=False)

    check_verb = case_verbs.add_parser("check", parents=[globals_])
    _add_json(check_verb)
    _case.add_check_arguments(check_verb)
    _judgement.add_input_argument(check_verb)
    _builds.add_accept_argument(check_verb)
    check_verb.set_defaults(handler=_case.handle_check, needs_configuration=False)

    sync_verb = case_verbs.add_parser("sync", parents=[globals_])
    _case.add_sync_arguments(sync_verb)
    _judgement.add_input_argument(sync_verb)
    _builds.add_accept_argument(sync_verb)
    sync_verb.set_defaults(handler=_case.handle_sync, json=False)

    refresh_verb = case_verbs.add_parser("refresh", parents=[globals_])
    _add_json(refresh_verb)
    refresh_verb.set_defaults(handler=_case.handle_refresh, needs_configuration=False)

    remove_verb = case_verbs.add_parser("remove", parents=[globals_])
    _case.add_remove_arguments(remove_verb)
    remove_verb.set_defaults(handler=_case.handle_remove, json=False)

    rechain_verb = case_verbs.add_parser("rechain", parents=[globals_])
    _add_json(rechain_verb)
    rechain_verb.set_defaults(handler=_case.handle_rechain)

    upgrade_verb = case_verbs.add_parser("upgrade", parents=[globals_])
    _upgrade.add_upgrade_arguments(upgrade_verb)
    upgrade_verb.set_defaults(
        handler=_upgrade.handle_upgrade, json=False, needs_configuration=False
    )

    config_parser = nouns.add_parser("config", parents=[globals_])
    config_verbs = config_parser.add_subparsers(dest="verb")

    config_show_verb = config_verbs.add_parser("show", parents=[globals_])
    _add_json(config_show_verb)
    _judgement.add_input_argument(config_show_verb)
    config_show_verb.set_defaults(handler=_configuration.handle_show)

    config_locate_verb = config_verbs.add_parser("locate", parents=[globals_])
    config_locate_verb.set_defaults(handler=_configuration.handle_locate, json=False)

    graph_parser = nouns.add_parser("graph", parents=[globals_])
    graph_verbs = graph_parser.add_subparsers(dest="verb")

    graph_check_verb = graph_verbs.add_parser("check", parents=[globals_])
    _add_json(graph_check_verb)
    _graph.add_check_arguments(graph_check_verb)
    _judgement.add_input_argument(graph_check_verb)
    _builds.add_accept_argument(graph_check_verb)
    graph_check_verb.set_defaults(handler=_graph.handle_check)

    graph_status_verb = graph_verbs.add_parser("status", parents=[globals_])
    _add_json(graph_status_verb, verbose="full hashes")
    _graph.add_status_arguments(graph_status_verb)
    _judgement.add_input_argument(graph_status_verb)
    _builds.add_accept_argument(graph_status_verb)
    graph_status_verb.set_defaults(handler=_graph.handle_status)

    node_parser = nouns.add_parser("node", parents=[globals_])
    node_verbs = node_parser.add_subparsers(dest="verb")

    node_show_verb = node_verbs.add_parser("show", parents=[globals_])
    _add_json(node_show_verb, verbose="full hashes")
    _node.add_show_arguments(node_show_verb)
    _judgement.add_input_argument(node_show_verb)
    _builds.add_accept_argument(node_show_verb)
    node_show_verb.set_defaults(handler=_node.handle_show)

    edge_parser = nouns.add_parser("edge", parents=[globals_])
    edge_verbs = edge_parser.add_subparsers(dest="verb")

    edge_show_verb = edge_verbs.add_parser("show", parents=[globals_])
    _add_json(
        edge_show_verb,
        verbose="full hashes; for an affirmed edge, the line differences of each changed end "
        "since its last affirmation; for an edge that is not affirmed, the current content of "
        "both ends",
    )
    _edge.add_show_arguments(edge_show_verb)
    _judgement.add_input_argument(edge_show_verb)
    _builds.add_accept_argument(edge_show_verb)
    edge_show_verb.set_defaults(handler=_edge.handle_show)

    edge_affirm_verb = edge_verbs.add_parser("affirm", parents=[globals_])
    _edge.add_affirm_arguments(edge_affirm_verb)
    _judgement.add_input_argument(edge_affirm_verb)
    _builds.add_accept_argument(edge_affirm_verb)
    edge_affirm_verb.set_defaults(handler=_edge.handle_affirm, json=False)
    edge_withdraw_verb = edge_verbs.add_parser("withdraw", parents=[globals_])
    _edge.add_withdraw_arguments(edge_withdraw_verb)
    edge_withdraw_verb.set_defaults(handler=_edge.handle_withdraw, json=False)

    proof_parser = nouns.add_parser("proof", parents=[globals_])
    proof_verbs = proof_parser.add_subparsers(dest="verb")

    proof_check_verb = proof_verbs.add_parser("check", parents=[globals_])
    _add_json(proof_check_verb)
    _proof.add_check_arguments(proof_check_verb)
    _judgement.add_input_argument(proof_check_verb)
    proof_check_verb.set_defaults(handler=_proof.handle_check)

    proof_generate_verb = proof_verbs.add_parser("generate", parents=[globals_])
    _add_json(proof_generate_verb)
    _proof.add_generate_arguments(proof_generate_verb)
    _judgement.add_input_argument(proof_generate_verb)
    proof_generate_verb.set_defaults(handler=_proof.handle_generate)

    proof_show_verb = proof_verbs.add_parser("show", parents=[globals_])
    _add_json(proof_show_verb)
    _proof.add_show_arguments(proof_show_verb)
    proof_show_verb.set_defaults(handler=_proof.handle_show, needs_configuration=False)

    proof_verify_verb = proof_verbs.add_parser("verify", parents=[globals_])
    _add_json(proof_verify_verb)
    _proof.add_verify_arguments(proof_verify_verb)
    _judgement.add_input_argument(proof_verify_verb)
    proof_verify_verb.set_defaults(handler=_proof.handle_verify, needs_configuration=False)

    return parser


def _version() -> str:
    """The installed package version, or ``unknown`` outside an installed distribution.

    Read at call time rather than import time, and never via
    ``sys.exit`` — argparse's own ``version`` action exits the process,
    which a caller running ``main`` in-process for its return value cannot
    observe.
    """
    return proof.affirmatrix_version()


def _add_json(parser: argparse.ArgumentParser, *, verbose: str | None = None) -> None:
    """Register ``--json`` (SEG-SREQ-098), and ``-v`` where a verb renders hashes.

    Only the verbs with a report call this. A write verb without one never does, so
    its namespace gets ``json=False`` from :func:`build_parser`'s own
    defaults instead of a flag nobody asked to see the shape of.
    """
    parser.add_argument("--json", action="store_true", help="a structured rendering of the report")
    if verbose:
        parser.add_argument("-v", "--verbose", action="store_true", help=verbose)
    else:
        parser.set_defaults(verbose=False)


__all__ = ["main"]
