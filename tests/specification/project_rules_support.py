"""Shared helpers of the verification suites for the rules that a project brings.

Not a specification. The modules that realize specifications import these
helpers: rules of a project, a case that names them, and the commands that judge
with them. The case is the one of the frozen evidence.

The tests use the command line and the files of a package where they can. These
names are fixed here, because a test needs them:

- ``Config.verdict_rules``: the path of the file, or ``None``.
- The field ``rules`` of the evidence manifest and of ``proof show --json``: a list
  with one entry ``{"file": ..., "source": ...}`` for each file of rules. The source
  is ``affirmatrix`` or ``case``. For a package without rules, ``proof show`` gives an
  empty list.
- The field ``rules`` of ``proof verify --json``: a list with one entry
  ``{"file": ..., "equals": [...]}``. The inner list holds ``affirmatrix``, ``case``,
  both or nothing.
- The field ``designEdgeStates`` of the evidence manifest: a list with one entry
  ``{"from": ..., "to": ..., "kind": ..., "state": ...}`` for each design edge.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

import affirmed_edges
import case_configuration
from affirmatrix.cli import main

from .evidence_support import (
    EVALUATION_DATE,
    REVISION,
    TIMESTAMP,
    Session,
    affirm_design,
    copy_bundle,
    run,
    scope_args,
    session,
)
from .proof_verify_support import bundle_args, read

KEY = "verdict-rules"


CORE, VERDICT = "core.lp", "verdict.lp"
#: Where the project keeps its rules, below the root of the case.
RULES_FILE = "rules/project.lp"

ERROR = "a test run ended with an error"
ACCEPTED_FAILURE = "the project accepts this open failure"
ACCEPTED_LINK = "nobody has affirmed this link yet"
JUDGED = "the rules of the project judged this scope"

#: Rules that accept a failed outcome and a link that nobody has affirmed.
LENIENT = f"""\
% The rules of a project: a failure and a link without a review are only notes.
satisfied(Item) :- node(Item, "Requirement").

blocks(Outcome, "{ERROR}") :- result(Outcome, "error").

note(Outcome, "{ACCEPTED_FAILURE}") :- result(Outcome, "failed").

reviewed("Refines").
reviewed("Verifies").
reviewed("Implements").
note(link(From, Type, To), "{ACCEPTED_LINK}") :-
    link(From, Type, To, "pending"), reviewed(Type).

note(scope, "{JUDGED}").
"""

PASSED_BLOCKS = "a passed outcome is not sufficient"
#: Rules that block what the rules of affirmatrix accept.
STRICT = f"""\
satisfied(Item) :- node(Item, "Requirement").
blocks(Outcome, "{PASSED_BLOCKS}") :- result(Outcome, "passed").
"""

#: The test whose outcome fails in the bundle of :func:`failing_bundle`.
FAILING_IDENTIFIER = "safe_data.api.plain.safe_data.detects_corruption"


def rules_of_affirmatrix(file: str = VERDICT) -> bytes:
    """The content of a file of rules in the installed package."""
    package = {CORE: "affirmatrix.drift", VERDICT: "affirmatrix.satisfaction"}[file]
    return resources.files(package).joinpath(file).read_bytes()


def failing_bundle(tmp_path: Path) -> Path:
    """A copy of the clean bundle in which one outcome in the scope failed."""
    bundle = copy_bundle(tmp_path, "failing")
    artifact = bundle / "twister.json"
    document = json.loads(artifact.read_text(encoding="utf-8"))
    changed = 0
    for suite in document["testsuites"]:
        for one in suite["testcases"]:
            if one["identifier"] == FAILING_IDENTIFIER:
                one["status"] = "failed"
                changed += 1
    assert changed == 1
    artifact.write_text(json.dumps(document), encoding="utf-8")
    return bundle


def judged_case(
    tmp_path: Path, capsys, *, failing: bool = False, unaffirmed: str | None = None
) -> Session:
    """A committed case with one run and without rules of its own.

    The rules of affirmatrix find nothing that blocks. With ``failing``, one outcome in the
    scope failed. ``unaffirmed`` names a kind of link that nobody has affirmed. Each of
    these two options makes the rules of affirmatrix block.
    """
    bundle = failing_bundle(tmp_path) if failing else copy_bundle(tmp_path, "first")
    opened = session(tmp_path, [bundle], capsys)
    if unaffirmed is None:
        affirm_design(opened, capsys)
        return opened
    assert run(capsys, "case", "sync", *opened.args())[0] == 0
    for kind in {"Refines", "Verifies", "Implements"} - {unaffirmed}:
        act = ["--kind", kind, "--role", "reviewer", "--reason", "Read.", "--revision", REVISION]
        assert run(capsys, "edge", "affirm", *opened.args(), *act)[0] == 0
    affirmed_edges.commit_case(opened.case)
    return opened


def name_rules(case: Path, name: object) -> None:
    """Write the key for the rules into the project layer."""
    case_configuration.edit(case, lambda project, _: project.update({KEY: name}))


def write_rules(case: Path, rules: str | bytes, name: str = RULES_FILE) -> Path:
    path = case / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(rules.encode("utf-8") if isinstance(rules, str) else rules)
    return path


def bring_rules(case: Path, rules: str | bytes, name: str = RULES_FILE) -> Path:
    """Write rules into the case, name them in its configuration, and commit both."""
    path = write_rules(case, rules, name)
    name_rules(case, name)
    affirmed_edges.commit_case(case)
    return path


@dataclass(frozen=True)
class Answer:
    """What one command gave: the exit status, the output and the error output."""

    status: int
    out: str
    err: str

    @property
    def text(self) -> str:
        return self.out + self.err

    @property
    def document(self) -> dict:
        return json.loads(self.out)


def ask(capsys, *argv: str) -> Answer:
    capsys.readouterr()
    status = main(list(argv))
    printed = capsys.readouterr()
    return Answer(status, printed.out, printed.err)


def judge(capsys, opened: Session, verb: str, *extra: str) -> Answer:
    """Run ``proof check`` or ``proof generate`` over the scope of the frozen evidence."""
    return ask(
        capsys,
        "proof",
        verb,
        *opened.evidence_args(),
        *scope_args(),
        *("--revision", REVISION, "--timestamp", TIMESTAMP, "--evaluation-date", EVALUATION_DATE),
        *extra,
    )


def packages(case: Path) -> list[Path]:
    """The directories of all packages of a case."""
    return sorted((case / "proofs").glob("*"))


def generate(capsys, opened: Session) -> Path:
    """Generate a package into the case; its directory."""
    answer = judge(capsys, opened, "generate")
    assert answer.status == 0, answer.text
    (identifier,) = re.findall(r"^snapshot: (\S+)$", answer.out, flags=re.MULTILINE)
    return opened.case / "proofs" / identifier


def verify(capsys, opened: Session, package: Path, *extra: str) -> Answer:
    """Run ``proof verify --json`` with the runs of the session."""
    bundles = bundle_args(opened, *opened.bundles)
    return ask(capsys, "proof", "verify", "--json", *opened.args(), str(package), *bundles, *extra)


def checks(answer: Answer) -> dict[str, dict]:
    """The checks of a report of ``proof verify --json``, by name."""
    return {check["name"]: check for check in answer.document["checks"]}


def sources(package: Path) -> dict[str, str]:
    """Whose rules a package holds, by file, as its manifest says it."""
    listed = read(package, "evidence_manifest").get("rules")
    assert listed is not None, "the manifest does not say whose rules judged the package"
    return {entry["file"]: entry["source"] for entry in listed}


def equal_rules(answer: Answer) -> dict[str, set[str]]:
    """What ``proof verify --json`` states about each file of rules."""
    listed = answer.document.get("rules")
    assert listed is not None, "the report does not say whose rules the package holds"
    return {entry["file"]: set(entry["equals"]) for entry in listed}


def findings(document: dict) -> list[tuple[str, str, str]]:
    """The severity, the condition and the subject of each finding of a report."""
    listed = document.get("diagnostics", document.get("findings"))
    return sorted((one["severity"], one["condition"], one["subject"]) for one in listed)
