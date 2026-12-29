"""The proof noun: ask the gate, generate a package, show it, verify it (SEG-SREQ-089).

``proof check`` reports the coverage the gate finds for a requested scope,
without generating anything; ``proof generate`` assembles and persists an
evidence package when the gate finds the scope ready, and refuses with the
gate's own report otherwise. ``proof show`` states what a package records and
judges nothing. ``proof verify`` runs the checks of the proof verifier and
reports each one. Neither of the last two writes anything, and neither asks for
an implementation revision.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path, PurePosixPath

from affirmatrix import drift, graph, proof, satisfaction
from affirmatrix.case import AffirmationStore
from affirmatrix.cli import _builds, _judgement, _outcome, _repository
from affirmatrix.config import PROJECT_FILE, Config, named_rules
from affirmatrix.satisfaction import Rules, RulesError, RulesSource
from affirmatrix.sources import SourceError, composed


def add_check_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--current", help="the producer supplying the current stream")
    parser.add_argument(
        "--scope", action="append", default=[], help="a requested requirement; repeatable"
    )
    parser.add_argument("--evaluation-date", help="ISO date a waiver's expiry is judged against")
    parser.add_argument("--timestamp", help="ISO timestamp the snapshot identifier is minted from")
    parser.add_argument("--revision", help="the implementation repository's revision, given as is")


def add_generate_arguments(parser: argparse.ArgumentParser) -> None:
    add_check_arguments(parser)
    parser.add_argument("--output-dir", help="relocate the whole write root here, not the case")


def add_show_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "package", help="a package: its snapshot identifier, a unique prefix, or its directory"
    )


def add_verify_arguments(parser: argparse.ArgumentParser) -> None:
    add_show_arguments(parser)
    parser.add_argument(
        "--affirmations",
        action="store_true",
        help="check that the case holds a review event for every design edge",
    )
    parser.add_argument(
        "--expect",
        action="append",
        metavar="DIGEST",
        help="the digest that the package has to have: sha256: and 64 hexadecimal digits",
    )


def handle_check(args: argparse.Namespace, config: Config, store: AffirmationStore) -> int:
    """Report the gate's coverage verdict for a requested scope.

    :implements: SEG-SREQ-090
    :implements: SEG-SREQ-091
    :implements: SEG-SREQ-229
    :implements: SEG-SREQ-231
    :implements: SEG-SREQ-510
    :implements: SEG-SREQ-516
    :implements: SEG-SREQ-519

    Rules that are not committed are named on the error output, because the output with
    ``--json`` is exactly the report of the gate.
    """
    built, _, error_status = _build(args, config, store)
    if built is None:
        return error_status
    try:
        gate_revision = _judgement.resolve_gate_revision(config, given=args.revision)
    except _judgement.JudgementError as error:
        _outcome.render_refusal(str(error), as_json=args.json)
        return _outcome.exit_for(_outcome.INDETERMINATE)
    try:
        rules = _rules_of(config)
        if (reason := _not_committed(config, rules)) is not None:
            print(f"note: {reason}; proof generate needs committed rules", file=sys.stderr)
        _, report = proof.check_readiness(
            built,
            args.scope,
            snapshot_timestamp=_judgement.resolve_timestamp(args.timestamp),
            evaluation_date=_judgement.resolve_evaluation_date(args.evaluation_date),
            current_revision=gate_revision,
            rules=rules,
        )
    except (proof.ScopeError, RulesError) as error:
        _outcome.render_refusal(str(error), as_json=args.json)
        return _outcome.exit_for(_outcome.INDETERMINATE)
    document = proof.coverage_report_document(report)
    if args.json:
        _outcome.render_json(document)
    else:
        print(f"blocked: {report.blocked}")
        for diagnostic in report.diagnostics:
            print(f"  {diagnostic.severity.value}: {diagnostic.condition} ({diagnostic.subject})")
    return _outcome.exit_for(_outcome.NEGATIVE if report.blocked else _outcome.POSITIVE)


def handle_generate(args: argparse.Namespace, config: Config, store: AffirmationStore) -> int:
    """Assemble and persist an evidence package, or refuse with the gate's report.

    :implements: SEG-SREQ-092
    :implements: SEG-SREQ-093
    :implements: SEG-SREQ-094
    :implements: SEG-SREQ-226
    :implements: SEG-SREQ-229
    :implements: SEG-SREQ-437
    :implements: SEG-SREQ-472
    :implements: SEG-SREQ-231
    :implements: SEG-SREQ-510
    :implements: SEG-SREQ-516
    :implements: SEG-SREQ-518
    :implements: SEG-SREQ-545
    """
    built, current, error_status = _build(args, config, store)
    if built is None:
        return error_status
    try:
        gate_revision = _judgement.resolve_gate_revision(config, given=args.revision)
    except _judgement.JudgementError as error:
        _outcome.render_refusal(str(error), as_json=args.json)
        return _outcome.exit_for(_outcome.INDETERMINATE)
    write_store = (
        AffirmationStore(root=Path(args.output_dir), namespace=store.namespace)
        if args.output_dir
        else store
    )
    try:
        documentation_builds = (
            composed.documentation_builds(current.config) if current.builds else ()
        )
    except SourceError as error:
        _outcome.render_refusal(str(error), as_json=args.json)
        return _outcome.exit_for(_outcome.INDETERMINATE)
    try:
        rules = _rules_of(config)
        if (reason := _not_committed(config, rules)) is not None:
            raise _judgement.JudgementError(f"{reason}; commit the case before you make a proof")
        package = proof.assemble(
            built,
            args.scope,
            snapshot_timestamp=_judgement.resolve_timestamp(args.timestamp),
            evaluation_date=_judgement.resolve_evaluation_date(args.evaluation_date),
            current_revision=gate_revision,
            evidence_bundles=composed.evidence_bundles(current.stream),
            documentation_builds=documentation_builds,
            last_act=next(reversed(store.acts()), None),
            rules=rules,
        )
    except (proof.ScopeError, RulesError, _judgement.JudgementError) as error:
        _outcome.render_refusal(str(error), as_json=args.json)
        return _outcome.exit_for(_outcome.INDETERMINATE)
    except proof.GenerationRefused as refusal:
        document = proof.coverage_report_document(refusal.coverage_report)
        if args.json:
            _outcome.render_json(document)
        else:
            print(f"refused: {refusal}")
            for diagnostic in refusal.coverage_report.diagnostics:
                print(
                    f"  {diagnostic.severity.value}: {diagnostic.condition} ({diagnostic.subject})"
                )
        return _outcome.exit_for(_outcome.NEGATIVE)
    written = proof.persist(package, write_store)
    report = {
        "snapshotId": package.scope.snapshot_id,
        "digest": package.digest,
        "documents": {name: str(written[name]) for name in package.documents},
        "rules": {name: str(written[name]) for name in package.rules},
    }
    if args.json:
        _outcome.render_json(report)
    else:
        print(f"snapshot: {package.scope.snapshot_id}")
        for name, path in sorted(written.items()):
            print(f"wrote {name}: {path}")
        print(f"digest: {package.digest}")
    return _outcome.exit_for(_outcome.POSITIVE)


def handle_show(args: argparse.Namespace, config: Config | None, store: AffirmationStore) -> int:
    """Report what an evidence package records, and judge nothing.

    :implements: SEG-SREQ-247
    :implements: SEG-SREQ-252
    :implements: SEG-SREQ-253
    :implements: SEG-SREQ-263
    :implements: SEG-SREQ-546
    :implements: SEG-SREQ-559

    Reads the documents and the rules of the package and nothing else: no run bundle,
    no current stream, and no configuration beyond the case root that names the
    package by identifier. Exits with status 0 whatever the package records.
    """
    directory = resolve_package(args.package, store)
    summary = proof.summarize(proof.read_package(directory))
    if args.json:
        _outcome.render_json(summary.as_document())
    else:
        _print_summary(summary)
    return _outcome.exit_for(_outcome.POSITIVE)


def handle_verify(args: argparse.Namespace, config: Config | None, store: AffirmationStore) -> int:
    """Verify an evidence package, report every check, and exit by what the checks found.

    :implements: SEG-SREQ-255
    :implements: SEG-SREQ-256
    :implements: SEG-SREQ-257
    :implements: SEG-SREQ-258
    :implements: SEG-SREQ-259
    :implements: SEG-SREQ-260
    :implements: SEG-SREQ-261
    :implements: SEG-SREQ-262
    :implements: SEG-SREQ-263
    :implements: SEG-SREQ-547
    :implements: SEG-SREQ-548
    :implements: SEG-SREQ-549

    Gives the verifier exactly the verification runs whose location the command
    line gives. A run that only the local layer locates is not used: it is the last
    run of this machine, and the package can be older. It also gives the
    case of the invocation when the affirmations are asked for. It resolves no
    revision: the verifier judges at the revision the package records. A check
    that failed gives status 1, whatever else was not judged; a check that was
    asked for and not judged gives status 2; otherwise status 0. An expected digest in
    another form is refused before anything of the package is read. A part of a digest is no
    digest, because somebody can make another package for a short part.
    """
    given = args.expect or []
    if len(given) > 1:
        raise _judgement.JudgementError(
            f"--expect is given {len(given)} times, and a package has only one digest"
        )
    expected = given[0] if given else None
    if expected is not None and not proof.is_digest(expected):
        raise _judgement.JudgementError(
            f"--expect {expected!r} is no digest of a package. A digest is sha256: and 64 "
            "hexadecimal digits in small letters, as proof generate prints it"
        )
    directory = resolve_package(args.package, store)
    try:
        report = proof.verify(
            directory,
            config=config,
            runs=() if config is None else _judgement.runs_given(config),
            builds=() if config is None else _judgement.builds_given(config),
            case=store if args.affirmations else None,
            expected_digest=expected,
        )
    except (SourceError, graph.GraphError, RulesError) as error:
        _outcome.render_refusal(str(error), as_json=args.json)
        return _outcome.exit_for(_outcome.INDETERMINATE)
    if args.json:
        _outcome.render_json(report.as_document())
    else:
        print(f"snapshot: {report.snapshot_id}")
        for check in report.checks:
            print(f"  {check.name:<17} {check.status:<11} {check.detail}".rstrip())
        for one in report.versions:
            print(
                f"  {one.program:<17} the package records version {one.recorded!a}, and this is "
                f"version {one.running!a}"
            )
        for one in report.rules:
            print(f"  {one.file:<17} {_equal_rules(one)}")
    if report.failed:
        return _outcome.exit_for(_outcome.NEGATIVE)
    if report.unjudged:
        return _outcome.exit_for(_outcome.INDETERMINATE)
    return _outcome.exit_for(_outcome.POSITIVE)


def _equal_rules(statement: proof.RulesStatement) -> str:
    """What the text report of ``proof verify`` says about one file of rules."""
    shipped = "the rules" if statement.file == drift.RULES_FILE else "the starter rules"
    names = {
        RulesSource.AFFIRMATRIX: f"{shipped} of affirmatrix",
        RulesSource.CASE: "the rules of the case",
    }
    if not statement.equals:
        return f"equals neither {shipped} of affirmatrix nor the rules of a given case"
    return f"equals {' and '.join(names[one] for one in statement.equals)}"


def resolve_package(name: str, store: AffirmationStore) -> Path:
    """The directory of the package that ``name`` gives: a path, an identifier or a prefix.

    :implements: SEG-SREQ-248
    :implements: SEG-SREQ-249
    :implements: SEG-SREQ-270

    A name that is a directory is a path, and reading it needs no case and no
    configuration. Any other name is an identifier or a prefix of one, looked
    up among the packages of the case. A prefix that names two packages, and a
    name that names none, are refused with status 2.
    """
    if not name:
        raise _judgement.JudgementError("a package needs a name: an identifier, a prefix or a path")
    if Path(name).is_dir():
        return Path(name)
    matches = [found for found in store.snapshot_ids() if found.startswith(name)]
    if len(matches) == 1:
        return store.proof_directory(matches[0])
    if not matches:
        raise _judgement.JudgementError(
            f"{name!r} is no directory, and the case at {store.root} holds no package "
            "with that identifier or prefix"
        )
    raise _judgement.JudgementError(
        f"{name!r} names {len(matches)} packages, so it names none: {', '.join(matches)}"
    )


def _printable(text: str) -> str:
    """A text of a package, without a sign that could change the look of the report."""
    return text if text.isprintable() else ascii(text)


def _print_summary(summary: proof.Summary) -> None:
    """The human-readable report of ``proof show``."""
    print(f"snapshot: {summary.snapshot_id}")
    print(f"digest: {summary.digest} (the files are not checked against it)")
    print(f"revision: {summary.revision}")
    print(f"design root: {summary.design_root}")
    print(f"requested scope: {', '.join(summary.requested_scope)}")
    print(f"member scope: {len(summary.member_scope)} names")
    print(f"total: {'yes' if summary.total else 'no'}")
    bundles = ", ".join(summary.run_bundles) if summary.run_bundles else "not recorded"
    print(f"run bundles: {bundles}")
    builds = summary.documentation_builds
    listed = "not recorded" if builds is None else ", ".join(builds) or "none"
    print(f"documentation builds: {listed}")
    print(f"last act: {summary.last_act or 'not recorded'}")
    print(f"rules:{'' if summary.rules else ' not recorded'}")
    for entry in summary.rules or ():
        print(f"  {entry['file']}: {entry['source']}")
    edges = summary.inactive_design_edges
    print(f"design edges not active: {'not recorded' if edges is None else len(edges)}")
    for edge in edges or ():
        print(f"  {edge['from']} -> {edge['to']} ({edge['kind']}): {edge['state']}")
    versions = summary.versions or {}
    listed = ", ".join(f"{name} {_printable(one)}" for name, one in sorted(versions.items()))
    print(f"versions: {listed or 'not recorded'}")
    print(f"findings: {len(summary.findings)}")
    for finding in summary.findings:
        print(f"  {finding['severity']}: {finding['condition']} ({finding['subject']})")
    print("requirements:")
    for entry in summary.requirements:
        print(f"  {entry.identifier}")
        print(f"    refined by: {', '.join(entry.refined_by) or 'none'}")
        print(f"    specifications: {', '.join(entry.specifications) or 'none'}")
        print(f"    implementations: {', '.join(entry.implementations) or 'none'}")
        outcomes = ", ".join(f"{name} {result}" for name, result in entry.outcomes)
        print(f"    outcomes: {outcomes or 'none'}")


def _refuse_uncommitted_case(store: AffirmationStore) -> None:
    """Refuse a case whose records came from a build with uncommitted changes.

    :implements: SEG-SREQ-434
    """
    held = store.uncommitted_builds()
    if held:
        raise _judgement.JudgementError(
            f"the case at {store.root} holds records from a documentation build that was made "
            f"with uncommitted changes ({', '.join(held)}); run case sync with a build that "
            "was made without them"
        )


def _refuse_uncommitted_acts(store: AffirmationStore) -> None:
    """Refuse a case with an act that its last commit does not hold.

    :implements: SEG-SREQ-473

    Without a commit, nobody stands behind the act, and its name can still change. A
    package that names it would then name an act that does not exist.
    """
    paths = {store.act_path(act).as_posix(): act for act in store.acts()}
    if not paths:
        return
    try:
        _repository.check_own_repository(store.root)
        held: frozenset[str] = frozenset()
        if _repository.has_commits(store.root):
            held = _repository.committed_paths(store.root, "HEAD", [Path(p) for p in paths])
    except _repository.RepositoryError as error:
        raise _judgement.JudgementError(
            f"the case holds acts of affirmation, and its history cannot be read: {error}"
        ) from error
    drafts = [path for path in paths if path not in held]
    if drafts:
        raise _judgement.JudgementError(
            f"the last commit of the case does not hold {', '.join(drafts)}; commit the "
            "affirmations first, and publish them before you make a proof"
        )


def _rules_of(config: Config) -> Rules:
    """The rules that the case names. Raises :class:`RulesError` if it names none.

    :implements: SEG-SREQ-586

    affirmatrix has no rules of its own to use instead: another version of affirmatrix
    could then give the same case another answer.
    """
    if config.verdict_rules is None:
        raise RulesError(
            f"{config.case / PROJECT_FILE} names no rules, so nothing says what is satisfied and "
            "what blocks a proof. 'affirmatrix case init' writes a file with starter rules, and "
            "says how to name it"
        )
    return satisfaction.rules_for(config.verdict_rules)


def _not_committed(config: Config, rules: Rules) -> str | None:
    """Why the last commit of the case does not hold the rules that judge it, or ``None``.

    :implements: SEG-SREQ-518
    :implements: SEG-SREQ-519

    The commit has to name the file in its own ``affirmatrix.yaml``, and to hold it with the
    bytes that judge the scope. The question is asked of the commit alone, so a staged
    change, a change that git hides and a changed symbolic link all count as not committed.
    """
    file = config.verdict_rules
    try:
        _repository.check_own_repository(config.case)
        if not _repository.has_commits(config.case):
            return f"the case has no commit, so the rules in {file} are not committed"
        project = _repository.read_committed_file(config.case, "HEAD", PurePosixPath(PROJECT_FILE))
        named = None if project is None else named_rules(config.case, project)
        if named is None or _inside(config.case, named) != _inside(config.case, file):
            return f"the last commit of the case does not name {file} as the file of its rules"
        held = _repository.read_committed_file(config.case, "HEAD", _inside(config.case, file))
    except _repository.RepositoryError as error:
        return f"the rules in {file} are not committed: {error}"
    if held != rules.content:
        return f"the last commit of the case does not hold {file} with its present content"
    return None


def _inside(case: Path, file: Path) -> PurePosixPath:
    """The path of a file from the root of its case, without a look at the file."""
    path = os.path.relpath(os.path.abspath(file), os.path.abspath(case))
    return PurePosixPath(Path(path).as_posix())


def _build(args: argparse.Namespace, config: Config, store: AffirmationStore):
    """The built graph and the current stream, or ``(None, None, exit_status)`` on refusal.

    Both proof verbs judge test evidence, so the current stream includes every
    declared verification run. A run without a location, and one that is refused,
    ends the verb here. So does a documentation build that nobody can make again, and
    an act that no commit of the case holds.
    """
    try:
        runs, missing = _judgement.split_runs(args.current, config)
        _judgement.require_runs(missing, config)
        current = _judgement.resolve_current(args, config, runs=runs)
        _builds.refuse_uncommitted(current.builds)
        _refuse_uncommitted_case(store)
        _refuse_uncommitted_acts(store)
    except (_judgement.JudgementError, SourceError) as error:
        _outcome.render_refusal(str(error), as_json=args.json)
        return None, None, _outcome.exit_for(_outcome.INDETERMINATE)
    try:
        derivation = drift.derive(
            recorded=store, current=current.stream, earlier=store.affirmed_edges()
        )
        built = graph.build(derivation)
    except (graph.GraphError, drift.DriftError, SourceError) as error:
        _outcome.render_refusal(str(error), as_json=args.json)
        return None, None, _outcome.exit_for(_outcome.INDETERMINATE)
    return built, current, None


__all__ = [
    "add_check_arguments",
    "add_generate_arguments",
    "add_show_arguments",
    "add_verify_arguments",
    "handle_check",
    "handle_generate",
    "handle_show",
    "handle_verify",
    "resolve_package",
]
