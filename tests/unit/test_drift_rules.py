"""The rules in ``core.lp``: the comparison with Python, and rules that cannot be used.

The fixture in ``conftest.py`` compares ``drift.derive`` with the rules in Python
(``python_states``) for each derivation that a developer test asks for. The first part
makes many derivations for it.
"""

from __future__ import annotations

import random
import re
from collections import Counter

import pytest

from affirmatrix import _rules, drift, gates, graph, records, satisfaction, taxonomy
from affirmatrix.case import AffirmationStore
from affirmatrix.records import LinkState

from .test_drift import (
    STALE,
    Source,
    affirmed,
    chain,
    declared,
    implementation,
    outcome,
    requirement,
    specification,
)
from .test_satisfaction_engine import CASE, REVISION, TODAY

GENERATED_PAIRS = 2_000
LEVELS = 5_000


# ── The rules in the file and the rules in Python ───────────────────────────


def _generated(chance: random.Random) -> dict:
    """A recorded and a current source of random size and disorder.

    Most edges have the kinds of nodes that they need, and some do not. Edges can be
    repeated, never affirmed, affirmed against other content, without one of their nodes,
    only recorded, or known only from an earlier act.
    """
    disorder = chance.choice((0.03, 0.15, 0.4))
    odd = chance.random() < 0.3

    def seed() -> str:
        return "v2" if chance.random() < disorder else "v1"

    makers = {f"R{number}": requirement for number in range(chance.choice((2, 5, 9, 30)))}
    requirements = list(makers)
    pairs: list[tuple[str, str, str]] = []
    for position, name in enumerate(requirements[1:], start=1):
        # Some chains are deep: the parent is then the requirement just before.
        lowest = position - 1 if chance.random() < 0.6 else 0
        parents = {chance.randint(lowest, position - 1) for _ in range(chance.randint(1, 3))}
        pairs += [("Refines", name, requirements[parent]) for parent in sorted(parents)]
    for name in chance.sample(requirements, k=len(requirements) // 2 + 1):
        makers |= {f"T-{name}": specification, f"C-{name}": implementation, f"O-{name}": outcome}
        pairs += [
            ("Verifies", f"T-{name}", name),
            ("Implements", f"C-{name}", name),
            ("Confirms", f"O-{name}", f"T-{name}"),
            ("Witnesses", f"O-{name}", f"C-{name}"),
        ]
    if odd:
        kinds = sorted(taxonomy.edge_kinds() - {"Refines"})
        pairs += [
            (chance.choice(kinds), *chance.sample(sorted(makers), k=2))
            for _ in range(chance.randint(1, 4))
        ]
    pairs = list(dict.fromkeys(pairs))
    chance.shuffle(pairs)

    held, earlier, current = [], [], []
    for kind, start, end in pairs:
        link = affirmed(kind, makers[start](start), makers[end](end))
        if chance.random() < disorder / 4:
            link = records.EdgeRecord(start, end, kind, LinkState.ACTIVE, STALE)
        if chance.random() < disorder / 2:
            if chance.random() < 0.5:
                held.append(declared(kind, start, end))
        elif chance.random() < disorder / 4:
            earlier.append(link)
        else:
            held.append(link)
        if chance.random() >= disorder / 8:
            current += [declared(kind, start, end)] * (2 if chance.random() < 0.03 else 1)
    present = [name for name in makers if chance.random() >= disorder / 8]
    return {
        "recorded": Source((), held),
        "current": Source([makers[name](name, seed()) for name in present], current),
        "earlier": earlier,
    }


def test_generated_sources_get_the_same_states_from_both_rules() -> None:
    """The fixture compares the two answers. The counts show that the sources differ."""
    chance = random.Random(5)
    counts: Counter[str] = Counter()
    for _ in range(GENERATED_PAIRS):
        try:
            derivation = drift.derive(**_generated(chance))
        except drift.DriftError as error:
            assert "cycle" in str(error)
            counts["cycle"] += 1
            continue
        edges = list(derivation.edges())
        counts.update(edge.state for edge in edges)
        strong = taxonomy.propagating_edge_kinds()
        counts.update(f"evidence {edge.state}" for edge in edges if edge.kind not in strong)
        counts["vanished"] += len(derivation.vanished)
        counts["repeated"] += len(edges) - len({(e.kind, e.from_id, e.to_id) for e in edges})

    assert min(counts[state] for state in LinkState) >= 1_000
    assert min(counts[f"evidence {state}"] for state in LinkState) >= 5
    assert min(counts[name] for name in ("cycle", "vanished", "repeated")) >= 30


@pytest.mark.skipif(
    not CASE.is_dir(),
    reason="The case of this project is not in this checkout: it is on a branch of its own.",
)
@pytest.mark.parametrize("step", [0, 1, 10], ids=["unchanged", "all changed", "some changed"])
def test_the_case_of_this_project_gets_the_same_states_from_both_rules(step: int) -> None:
    """The case is the recorded and the current source. ``step`` picks the changed nodes.

    The case can hold links that nobody has affirmed yet. The test affirms them, so that
    a change below them is visible.
    """
    recorded = AffirmationStore(root=CASE)
    before = {node.local_id: node for node in recorded.nodes()}
    held = [
        affirmed(edge.kind, before[edge.from_id], before[edge.to_id]) for edge in recorded.edges()
    ]
    drift.derive(recorded=recorded, current=recorded, earlier=recorded.affirmed_edges())

    changed = set(sorted(before)[::step]) if step else set()
    current = [
        requirement(name, "changed") if name in changed and node.kind == "Requirement" else node
        for name, node in before.items()
    ]
    derivation = drift.derive(recorded=Source((), held), current=Source(current, held))

    found = {edge.state for edge in derivation.edges()}
    if step == 0:
        assert found == {LinkState.ACTIVE}
    elif step == 1:
        assert found == {LinkState.DIRECTLY_OUTDATED, LinkState.DOUBLY_OUTDATED}
    else:
        assert found == set(LinkState) - {LinkState.PENDING, LinkState.BROKEN}


@pytest.mark.parametrize("lowest", [LinkState.ACTIVE, LinkState.PENDING])
def test_suspicion_goes_up_through_thousands_of_levels(lowest: LinkState) -> None:
    nodes = [requirement(f"R{number}") for number in range(LEVELS)]
    held = [affirmed("Refines", low, high) for high, low in zip(nodes, nodes[1:], strict=False)]
    current = [declared("Refines", edge.from_id, edge.to_id) for edge in held]
    if lowest is LinkState.PENDING:
        held.pop()

    derivation = drift.derive(recorded=Source((), held), current=Source(nodes, current))

    *above, last = [edge.state for edge in derivation.edges()]
    assert last is lowest
    expected = LinkState.ACTIVE if lowest is LinkState.ACTIVE else LinkState.TRANSITIVELY_SUSPECT
    assert set(above) == {expected}


@pytest.mark.parametrize("name", ["a\0b", "a\ud800b", 'a", "b'], ids=["nul", "surrogate", "quote"])
def test_an_identifier_that_the_engine_cannot_read_has_a_state_too(name: str) -> None:
    """The rules get a number for each identifier."""
    nodes = [requirement(name), requirement("R")]
    current = Source(nodes, [declared("Refines", name, "R")])
    (edge,) = drift.derive(recorded=Source(), current=current).edges()
    assert (edge.from_id, edge.state) == (name, LinkState.PENDING)


# ── One list of strong kinds ────────────────────────────────────────────────


@pytest.mark.parametrize("rules_of", [drift, satisfaction], ids=["core.lp", "verdict.lp"])
def test_the_rules_name_the_strong_kinds_of_the_taxonomy(rules_of) -> None:
    """A reader sees the list in each file, so this test keeps the lists equal."""
    rules = rules_of._package_rules()
    text = rules if isinstance(rules, str) else rules.text
    strong = _rules.derive(text, [], ("strong",))["strong"]
    assert strong == {(kind,) for kind in taxonomy.propagating_edge_kinds()}


# ── Rules that do not give one state for each edge ──────────────────────────

EVERY_LINK_ACTIVE = 'state(F, T, X, "active") :- link(F, T, X, _).'


@pytest.mark.parametrize(
    ("rules", "message"),
    [
        ('state(F, "Refines", X, "active") :- link(F, "Refines", X, _).', "gives no state for the"),
        (
            EVERY_LINK_ACTIVE + 'state(F, T, X, "broken") :- link(F, T, X, _).',
            "more than one state",
        ),
        ('state(F, T, X, "fine") :- link(F, T, X, _).', "wrong statement"),
        (EVERY_LINK_ACTIVE + 'state(98, "Refines", 99, "active").', "wrong statement"),
        (EVERY_LINK_ACTIVE + 'state("active").', "wrong statement"),
        (EVERY_LINK_ACTIVE + "state.", "wrong statement"),
        ("state(", "core.lp gives no states"),
        ("a :- not b. b :- not a.", "more than one answer"),
    ],
    ids=["none", "two", "unknown", "other link", "arity", "no arguments", "syntax", "two answers"],
)
def test_rules_without_exactly_one_state_for_each_edge_are_an_error(
    rules: str, message: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.undo()
    monkeypatch.setattr(drift, "_package_rules", lambda: rules)
    recorded, current = chain()
    with pytest.raises(drift.DriftError, match=re.escape(message)):
        drift.derive(recorded=recorded, current=current)


def test_rules_of_the_gate_that_speak_about_states_change_no_state() -> None:
    """The states are an input of the second program. They do not come out of it."""
    recorded, current = chain(impl_seed="v2")
    built = graph.build(drift.derive(recorded=recorded, current=current))
    before = {(edge.from_id, edge.state) for edge in built.edges}
    rules = """
        satisfied(Item) :- node(Item, "Requirement").
        state(F, T, X, "active") :- link(F, T, X, _).
        blocks(link(F, T, X), "strong edge not active") :- state(F, T, X, "active").
    """
    report = gates.package_gate(
        built, evaluation_date=TODAY, current_revision=REVISION, rules=rules
    )
    assert {(edge.from_id, edge.state) for edge in report.unready_edges} == before
    assert before == {
        ("pkg.fn", LinkState.DIRECTLY_OUTDATED),
        ("SREQ-1", LinkState.TRANSITIVELY_SUSPECT),
    }
