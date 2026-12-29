"""Verification suite for the conditions that a leaf and a parent must meet.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. Every
graph is built in memory from literal records. The tests start from a graph in
which the requirement is satisfied, change one thing, and read the verdict of the
satisfaction evaluator.
"""

from __future__ import annotations

import pytest

from affirmatrix import satisfaction
from affirmatrix.records import LinkState, TestResult

from . import rules_support as support


@pytest.mark.parametrize("state", support.NOT_ACTIVE)
@pytest.mark.parametrize("kind", ["Verifies", "Implements"])
def test_a_leaf_needs_an_active_link_from_a_test_and_from_an_implementation(
    kind: str, state: LinkState
) -> None:
    """A leaf is not satisfied if its only link from a test or an implementation is not active.

    A leaf has one Verifies link, one Implements link and one passed outcome. Both
    links are active, and the leaf is satisfied. Then the test changes the state of
    one of the two links. The leaf is not satisfied. This holds for each of the two
    links, and for every state that is not active.

    :verifies: SEG-SREQ-006
    :test-id: SEG-TS-665
    """
    nodes, links = support.covered("SREQ-1")
    assert satisfaction.evaluate(
        support.build(nodes, links), rules=satisfaction.starter_rules()
    ).is_satisfied("SREQ-1")

    changed = support.build(nodes, support.in_state(links, kind, "SREQ-1", state))
    assert not satisfaction.evaluate(changed, rules=satisfaction.starter_rules()).is_satisfied(
        "SREQ-1"
    )


@pytest.mark.parametrize("state", support.NOT_ACTIVE)
def test_a_test_with_a_link_that_is_not_active_still_needs_an_outcome(state: LinkState) -> None:
    """A test specification still needs an outcome if its link to the leaf is not active.

    A satisfied leaf gets a second test specification. The Verifies link of this
    specification is not active, and the specification has no outcome. The leaf is
    not satisfied. Then the specification gets a passed outcome that witnesses the
    implementation, and the leaf is satisfied. This holds for every state that is
    not active.

    :verifies: SEG-SREQ-006
    :test-id: SEG-TS-666
    """
    nodes, links = support.covered("SREQ-1")
    nodes.append(support.specification("TS-2"))
    links.append(support.link("Verifies", "TS-2", "SREQ-1", state))
    assert not satisfaction.evaluate(
        support.build(nodes, links), rules=satisfaction.starter_rules()
    ).is_satisfied("SREQ-1")

    nodes.append(support.outcome("run-2/TS-2", TestResult.PASSED))
    links.append(support.link("Confirms", "run-2/TS-2", "TS-2"))
    links.append(support.link("Witnesses", "run-2/TS-2", "SREQ-1/code"))
    assert satisfaction.evaluate(
        support.build(nodes, links), rules=satisfaction.starter_rules()
    ).is_satisfied("SREQ-1")


@pytest.mark.parametrize("result", [TestResult.FAILED, TestResult.ERROR])
def test_a_failing_outcome_without_a_waiver_leaves_the_leaf_unsatisfied(
    result: TestResult,
) -> None:
    """A leaf is not satisfied if one of its outcomes failed and no waiver excuses it.

    A leaf has one test specification with one passed outcome, and the leaf is
    satisfied. Then the specification gets a second outcome that witnesses the
    implementation. The result of this outcome is failed, and no waiver excuses it.
    The leaf is not satisfied. The same holds when the result is error.

    :verifies: SEG-SREQ-006
    :test-id: SEG-TS-667
    """
    nodes, links = support.covered("SREQ-1")
    assert satisfaction.evaluate(
        support.build(nodes, links), rules=satisfaction.starter_rules()
    ).is_satisfied("SREQ-1")

    nodes.append(support.outcome("run-2/TS-1", result))
    links.append(support.link("Confirms", "run-2/TS-1", "SREQ-1/spec"))
    links.append(support.link("Witnesses", "run-2/TS-1", "SREQ-1/code"))
    assert not satisfaction.evaluate(
        support.build(nodes, links), rules=satisfaction.starter_rules()
    ).is_satisfied("SREQ-1")


def _parent_with_a_test_of_its_own(result: TestResult) -> support.Records:
    """A covered child, and a parent that also has a test, code and an outcome."""
    child_nodes, child_links = support.covered("SREQ-1")
    parent_nodes, parent_links = support.covered("SYS-1", result)
    refines = support.link("Refines", "SREQ-1", "SYS-1")
    return [*child_nodes, *parent_nodes], [*child_links, *parent_links, refines]


@pytest.mark.parametrize("state", support.NOT_ACTIVE)
@pytest.mark.parametrize("kind", ["Verifies", "Implements"])
def test_a_link_of_a_parent_that_is_not_active_leaves_it_unsatisfied(
    kind: str, state: LinkState
) -> None:
    """A parent is not satisfied if its own link from a test or an implementation is not active.

    A parent has one satisfied child, and also a Verifies link and an Implements
    link of its own. Both links are active, and the parent is satisfied. Then the
    test changes the state of one of the two links. The parent is not satisfied,
    and the child is still satisfied. This holds for each of the two links, and for
    every state that is not active.

    :verifies: SEG-SREQ-007
    :test-id: SEG-TS-668
    """
    nodes, links = _parent_with_a_test_of_its_own(TestResult.PASSED)
    verdict = satisfaction.evaluate(support.build(nodes, links), rules=satisfaction.starter_rules())
    assert verdict.satisfaction == {"SREQ-1": True, "SYS-1": True}

    changed = support.build(nodes, support.in_state(links, kind, "SYS-1", state))
    assert satisfaction.evaluate(changed, rules=satisfaction.starter_rules()).satisfaction == {
        "SREQ-1": True,
        "SYS-1": False,
    }


@pytest.mark.parametrize("result", list(TestResult))
def test_the_outcome_of_the_own_test_of_a_parent_does_not_matter(result: TestResult) -> None:
    """The result of a parent's own test does not change whether the parent is satisfied.

    A parent has one satisfied child, and also an active Verifies link and an
    active Implements link of its own. Its test has one outcome. The parent is
    satisfied. This holds for every result of the outcome, also for failed.

    :verifies: SEG-SREQ-007
    :test-id: SEG-TS-669
    """
    built = support.build(*_parent_with_a_test_of_its_own(result))

    assert satisfaction.evaluate(built, rules=satisfaction.starter_rules()).satisfaction == {
        "SREQ-1": True,
        "SYS-1": True,
    }


@pytest.mark.parametrize("witnessed", ["absent", "no-implementation"])
def test_an_outcome_counts_only_if_the_implementation_that_it_witnesses_is_in_the_graph(
    witnessed: str,
) -> None:
    """An outcome is no evidence if it witnesses an absent node or no implementation.

    A leaf has an active Verifies link, an active Implements link and one passed
    outcome that witnesses the implementation. The leaf is satisfied. Then the
    Witnesses link of the outcome leads to another node. In one case, this node is
    absent from the graph. In the other case, it is a test specification. In each
    case, the leaf is not satisfied, and the outcome is discarded.

    :verifies: SEG-SREQ-355
    :test-id: SEG-TS-678
    """
    nodes, links = support.covered("SREQ-1")
    assert satisfaction.evaluate(
        support.build(nodes, links), rules=satisfaction.starter_rules()
    ).is_satisfied("SREQ-1")

    target = {"absent": "ABSENT", "no-implementation": "SREQ-1/spec"}[witnessed]
    links = [link for link in links if link.kind != "Witnesses"]
    links.append(support.link("Witnesses", "SREQ-1/outcome", target))
    verdict = satisfaction.evaluate(support.build(nodes, links), rules=satisfaction.starter_rules())

    assert not verdict.is_satisfied("SREQ-1")
    assert verdict.discarded_outcomes == {"SREQ-1/outcome"}
