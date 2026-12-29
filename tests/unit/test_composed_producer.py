"""The composed producer: chaining, and building it from a configuration (SEG-SREQ-142).

The configuration tests write a case in ``tmp_path`` (the ``composed_config``
fixture) whose inputs lie in the frozen toolbox evidence fixture:
the repository is the fixture's ``sources`` tree and the requirement source
directory is a path beneath it. An anchor's path is computed from that
directory and the need's document name, so no requirement source file has to
exist.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path

import pytest

from affirmatrix import config, graph
from affirmatrix.records import ContentAnchor, EdgeRecord, LinkState, NodeRecord
from affirmatrix.sources import SourceError
from affirmatrix.sources.composed import ComposedProducer, evidence_bundles, from_config, one_tested
from affirmatrix.sources.content import ExtractorError
from affirmatrix.sources.outcomes import TwisterOutcomeExtractor, bundle_digest
from affirmatrix.sources.store import StoreLoader

ConfigWriter = Callable[..., Path]


_DIGEST = bytes(32)
SUBSTREAM_REQUIREMENT = "doc/requirement-specification/detailed.rst"


def _node(local_id: str, kind: str = "Requirement") -> NodeRecord:
    anchor = ContentAnchor(digest=_DIGEST, repository="r", path="p", locator="l")
    return NodeRecord(local_id=local_id, kind=kind, content_anchors={"contentHash": anchor})


def _edge(from_id: str, to_id: str) -> EdgeRecord:
    return EdgeRecord(from_id=from_id, to_id=to_id, kind="Refines", state=LinkState.PENDING)


class _Source:
    def __init__(self, nodes: list[NodeRecord], edges: list[EdgeRecord]) -> None:
        self._nodes, self._edges = nodes, edges

    def nodes(self) -> Iterator[NodeRecord]:
        yield from self._nodes

    def edges(self) -> Iterator[EdgeRecord]:
        yield from self._edges


class _Titled(_Source):
    def __init__(self, **titles: str) -> None:
        super().__init__([], [])
        self._titles = titles

    def title(self, local_id: str) -> str | None:
        return self._titles.get(local_id)


def test_a_title_comes_from_the_first_member_that_has_one() -> None:
    """A member without titles is passed over."""
    composed = ComposedProducer([_Source([], []), _Titled(A="", B="b"), _Titled(A="a", C="c")])

    assert [composed.title(one) for one in "ABCD"] == ["", "b", "c", None]


def _anchors(source) -> list[ContentAnchor]:
    return [a for node in source.nodes() for a in node.content_anchors.values()]


def _load(path: Path) -> config.Config:
    return config.load(path.parent)


def _with_runs(write: ConfigWriter, *bundles: Path, **options):
    """The source of a configuration that declares and locates a run for each bundle."""
    runs = {f"run-{number}": bundle for number, bundle in enumerate(bundles)}
    return from_config(_load(write(runs=runs, **options)), runs=tuple(runs))


# --- chaining ---------------------------------------------------------------


def test_composed_producer_yields_nodes_in_member_order() -> None:
    first = _Source([_node("A"), _node("B")], [])
    second = _Source([_node("C")], [])
    assert [n.local_id for n in ComposedProducer([first, second]).nodes()] == ["A", "B", "C"]


def test_composed_producer_yields_edges_in_member_order() -> None:
    first = _Source([], [_edge("A", "B")])
    second = _Source([], [_edge("C", "D")])
    edges = ComposedProducer([first, second]).edges()
    assert [(e.from_id, e.to_id) for e in edges] == [("A", "B"), ("C", "D")]


def test_composed_producer_can_be_walked_twice() -> None:
    producer = ComposedProducer([_Source([_node("A")], [_edge("A", "B")])])
    assert list(producer.nodes()) == list(producer.nodes())
    assert list(producer.edges()) == list(producer.edges())


def test_composed_producer_of_no_members_supplies_nothing() -> None:
    producer = ComposedProducer([])
    assert list(producer.nodes()) == []
    assert list(producer.edges()) == []


def test_composed_producer_leaves_a_duplicate_identifier_to_the_graph_builder() -> None:
    producer = ComposedProducer([_Source([_node("A")], []), _Source([_node("A")], [])])
    assert [n.local_id for n in producer.nodes()] == ["A", "A"]
    with pytest.raises(graph.GraphError):
        graph.build(producer)


def test_composed_producer_lets_a_member_failure_while_streaming_propagate() -> None:
    class Failing:
        def nodes(self) -> Iterator[NodeRecord]:
            yield _node("A")
            raise ExtractorError("the source file vanished")

        def edges(self) -> Iterator[EdgeRecord]:
            return iter(())

    stream = ComposedProducer([Failing()]).nodes()
    next(stream)
    with pytest.raises(SourceError, match="vanished") as caught:
        next(stream)
    assert isinstance(caught.value, ExtractorError)


# --- from_config -------------------------------------------------------------


def test_from_config_without_a_locator_is_refused() -> None:
    """SEG-SREQ-142."""
    with pytest.raises(SourceError, match="no entry in 'records'"):
        from_config(config.Config(namespace="https://example.org/"))


def test_from_config_names_an_input_without_a_location(composed_config: ConfigWriter) -> None:
    """SEG-SREQ-418."""
    loaded = _load(composed_config())
    located = {name: path for name, path in loaded.locations.items() if name != "toolbox"}
    with pytest.raises(SourceError, match=r"'toolbox' has no location.*--input toolbox=PATH"):
        from_config(replace(loaded, locations=located))


def test_from_config_refuses_runs_of_two_repositories() -> None:
    """SEG-SREQ-421."""
    run = config.InputKind.VERIFICATION_RUN
    two = config.Config(
        namespace="https://example.org/",
        inputs={name: config.Input(name, run, (f"repo-{name}",)) for name in ("a", "b")},
    )
    with pytest.raises(SourceError, match="repo-a, repo-b"):
        one_tested(two, ["a", "b"])


def test_from_config_requirements_only_supplies_29_nodes_and_22_edges_anchored_at_the_repository(
    composed_config: ConfigWriter,
) -> None:
    source = from_config(_load(composed_config(content=False)))
    nodes = list(source.nodes())
    assert (len(nodes), len(list(source.edges()))) == (29, 22)
    anchors = {a.path for a in _anchors(source)}
    assert SUBSTREAM_REQUIREMENT in anchors
    assert all(path.startswith("doc/requirement-specification/") for path in anchors)
    assert {a.repository for a in _anchors(source)} == {"toolbox"}
    first = next(iter(nodes))
    assert first.content_anchors["contentHash"].locator == f"need:{first.local_id}"


def test_from_config_extractor_only_supplies_31_nodes_and_40_edges_anchored_at_the_repository(
    composed_config: ConfigWriter,
) -> None:
    source = from_config(_load(composed_config(requirements=False)))
    assert (len(list(source.nodes())), len(list(source.edges()))) == (31, 40)
    assert {a.path for a in _anchors(source)} == {
        "include/safe_data/safe_data.h",
        "src/safe_data.c",
        "tests/safe_data/src/main.c",
    }
    assert {a.repository for a in _anchors(source)} == {"toolbox"}


def test_from_config_with_all_three_blocks_chains_requirements_before_content(
    composed_config: ConfigWriter,
) -> None:
    source = from_config(_load(composed_config()))
    kinds = [n.kind for n in source.nodes()]
    assert len(kinds) == 60
    assert len(list(source.edges())) == 62
    assert kinds[:29] == ["Requirement"] * 29
    assert "Requirement" not in kinds[29:]


def test_from_config_accepts_a_source_directory_equal_to_the_repository(
    composed_config: ConfigWriter, tmp_path: Path
) -> None:
    directory = tmp_path / "doc"
    path = composed_config(repository=directory, source=directory, content=False)
    anchors = {a.path for a in _anchors(from_config(_load(path)))}
    assert "detailed.rst" in anchors


def test_from_config_refuses_a_missing_export_as_a_source_error(
    composed_config: ConfigWriter, tmp_path: Path
) -> None:
    path = composed_config(content=False)
    document = path.read_text(encoding="utf-8").replace("needs.json", "absent.json")
    path.write_text(document, encoding="utf-8")
    with pytest.raises(SourceError, match="cannot be read"):
        from_config(_load(path))


def test_from_config_surfaces_a_missing_source_file_as_a_source_error_when_streamed(
    composed_config: ConfigWriter, tmp_path: Path
) -> None:
    empty = tmp_path / "empty-repository"
    empty.mkdir()
    path = composed_config(repository=empty, requirements=False)
    source = from_config(_load(path))  # the exports and Doxygen trees read; no source yet
    with pytest.raises(SourceError):
        list(source.nodes())


# --- outcomes -----------------------------------------------------------------

RUN_BUNDLES = Path(__file__).resolve().parents[1] / "fixtures" / "run_bundles"
CLEAN = RUN_BUNDLES / "clean"


def _extractors(source) -> list[TwisterOutcomeExtractor]:
    return [m for m in source.sources if isinstance(m, TwisterOutcomeExtractor)]


def test_from_config_with_a_bundle_supplies_136_nodes_and_214_edges(
    composed_config: ConfigWriter,
) -> None:
    source = _with_runs(composed_config, CLEAN)
    assert (len(list(source.nodes())), len(list(source.edges()))) == (136, 214)


def test_from_config_with_no_bundle_supplies_no_evidence_and_reads_none(
    composed_config: ConfigWriter,
) -> None:
    """SEG-SREQ-229: no bundle named, no outcome extractor, nothing read."""
    source = from_config(_load(composed_config()))
    assert _extractors(source) == []
    assert "TestOutcome" not in {n.kind for n in source.nodes()}


def test_from_config_chains_the_outcome_extractor_after_the_content_extractor(
    composed_config: ConfigWriter,
) -> None:
    kinds = [n.kind for n in _with_runs(composed_config, CLEAN).nodes()]
    assert "TestOutcome" not in kinds[:60]
    assert kinds[60:] == ["TestOutcome"] * 76


def test_from_config_anchors_an_outcome_at_the_digest_of_its_bundle(
    composed_config: ConfigWriter,
) -> None:
    """SEG-SREQ-190."""
    source = _with_runs(composed_config, CLEAN)
    outcomes = [n for n in source.nodes() if n.kind == "TestOutcome"]
    anchors = [a for n in outcomes for a in n.content_anchors.values()]
    assert {(a.repository, a.path) for a in anchors} == {(bundle_digest(CLEAN), "twister.json")}
    assert all(a.locator.startswith("nodeid:") for a in anchors)


def test_from_config_builds_one_extractor_over_all_the_bundles_in_the_order_named(
    composed_config: ConfigWriter, tmp_path: Path
) -> None:
    first = shutil.copytree(CLEAN, tmp_path / "one")
    second = shutil.copytree(CLEAN, tmp_path / "two")
    (first / "run.name").write_text("run-one\n", encoding="utf-8")
    (second / "run.name").write_text("run-two\n", encoding="utf-8")
    source = _with_runs(composed_config, first, second)
    (extractor,) = _extractors(source)
    assert [bundle.name for bundle in extractor.bundles] == ["one", "two"]


def test_from_config_reads_a_bundle_named_twice_once(
    composed_config: ConfigWriter, tmp_path: Path
) -> None:
    """SEG-SREQ-232."""
    link = tmp_path / "link-to-clean"
    link.symlink_to(CLEAN, target_is_directory=True)
    source = _with_runs(composed_config, CLEAN, CLEAN.parent / "clean", link)
    (extractor,) = _extractors(source)
    assert len(extractor.bundles) == 1
    assert len([n for n in source.nodes() if n.kind == "TestOutcome"]) == 76


def test_from_config_refuses_bundles_without_specifications(
    composed_config: ConfigWriter,
) -> None:
    """SEG-SREQ-235."""
    with pytest.raises(SourceError, match="TestSpecification"):
        _with_runs(composed_config, CLEAN, content=False)


def test_from_config_without_implementations_supplies_no_witnesses_edge(
    composed_config: ConfigWriter,
) -> None:
    source = _with_runs(composed_config, CLEAN, requirements=False, implementations=False)
    (extractor,) = _extractors(source)
    assert [e.kind for e in extractor.edges()] == ["Confirms"] * 76


def test_from_config_refuses_a_bundle_path_that_is_not_a_directory(
    composed_config: ConfigWriter, tmp_path: Path
) -> None:
    """SEG-SREQ-224."""
    plain = tmp_path / "plain-file"
    plain.write_text("not a bundle\n", encoding="utf-8")
    with pytest.raises(SourceError, match="not a directory"):
        _with_runs(composed_config, plain)


def test_a_composed_producer_gives_the_bundle_digest_of_each_outcome(
    composed_config: ConfigWriter,
) -> None:
    source = _with_runs(composed_config, CLEAN)
    digests = evidence_bundles(source)
    assert len(digests) == 76
    assert set(digests.values()) == {bundle_digest(CLEAN)}


def test_a_source_that_is_not_composed_gives_no_bundle_digest(would_be_store_copy: Path) -> None:
    assert evidence_bundles(StoreLoader(root=would_be_store_copy)) == {}
