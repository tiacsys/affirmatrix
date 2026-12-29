"""The composed producer — the configured readers presented as one current stream.

:class:`ComposedProducer` chains record sources: its nodes are every member's
nodes in member order, then its edges every member's edges in member order.
It checks nothing across members. A local identifier two members both supply
is the graph builder's to refuse, and an edge to an identifier no member
supplies is the builder's to report as broken; neither is this class's
business. It wraps nothing either: an error a member raises while its records
are being taken is already a :class:`~affirmatrix.sources.SourceError`.

The producer also hands back the bytes behind a hash
(:meth:`ComposedProducer.content`). It asks each member that can, in member
order, and the first answer wins.

:func:`from_config` builds the producer a configuration describes:

* One requirements reader for each locator of requirements, then the content
  extractors for the locators of implementations and test specifications,
  chained in that order. The records of a locator belong to the repository
  that holds its text or its code.
* The verification runs the caller names (``runs``) are the evidence view. They
  go to one outcome extractor, chained last, which reads and checks every one of
  them (SEG-SREQ-229). With none named, no extractor is built, no run is read and
  the stream holds no test evidence. The extractor needs a locator of
  test specifications, because a result maps to a test specification through
  the test-case export; without one the composition is refused (SEG-SREQ-235). A
  locator of implementations is optional: without it no Witnesses edge is
  supplied.
* An input that a locator needs and that has no location is refused, naming the
  input (SEG-SREQ-418).
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import zip_longest
from pathlib import Path

from affirmatrix.config import (
    Config,
    ContentLocator,
    ImplementationInputs,
    RequirementsLocator,
    SpecificationInputs,
)
from affirmatrix.records import ContentSource, EdgeRecord, NodeRecord, RecordSource, TitleSource
from affirmatrix.sources import SourceError, _exports, builds
from affirmatrix.sources.content import CSourceExtractor, Placement
from affirmatrix.sources.outcomes import TwisterOutcomeExtractor, bundle_digest
from affirmatrix.sources.reqs import RequirementsReader


@dataclass(frozen=True, slots=True)
class ComposedProducer:
    """Several record sources chained into one, in the order they are given."""

    sources: Sequence[RecordSource]

    def __post_init__(self) -> None:
        object.__setattr__(self, "sources", tuple(self.sources))

    def nodes(self) -> Iterator[NodeRecord]:
        """Every member's nodes, member by member."""
        for source in self.sources:
            yield from source.nodes()

    def edges(self) -> Iterator[EdgeRecord]:
        """Every member's edges, member by member."""
        for source in self.sources:
            yield from source.edges()

    def content(self, local_id: str, hash_name: str) -> bytes | None:
        """The bytes behind one hash, from the first member that answers.

        :implements: SEG-SREQ-311

        A member that is not a :class:`~affirmatrix.records.ContentSource`, such
        as the outcome reader, is passed over. So is a member that answers
        ``None``. The first answer wins.
        """
        for source in self.sources:
            if isinstance(source, ContentSource):
                data = source.content(local_id, hash_name)
                if data is not None:
                    return data
        return None

    def title(self, local_id: str) -> str | None:
        """The title of a node, from the first member that has one."""
        for source in self.sources:
            if isinstance(source, TitleSource):
                title = source.title(local_id)
                if title is not None:
                    return title
        return None

    def evidence_bundles(self) -> Mapping[str, str]:
        """For each outcome a member supplies, the digest of the run bundle it came from.

        Members that supply no outcomes from bundles add nothing.
        """
        provenance: dict[str, str] = {}
        for source in self.sources:
            if isinstance(source, TwisterOutcomeExtractor):
                provenance.update(source.evidence_bundles())
        return provenance


def evidence_bundles(source: RecordSource) -> Mapping[str, str]:
    """The run bundle digest of each outcome a record source supplies from a bundle.

    Empty for a source that is not a composed producer, such as a would-be
    store, whose outcomes come from no bundle.

    :implements: SEG-SREQ-226
    """
    return source.evidence_bundles() if isinstance(source, ComposedProducer) else {}


def documentation_builds(config: Config) -> tuple[str, ...]:
    """The digest of each documentation build that the locators read, sorted.

    :implements: SEG-SREQ-437
    """
    return tuple(
        sorted({bundle_digest(builds.location_of(config, name)) for name in builds.names(config)})
    )


#: Gives the bytes of a file at a commit: the repository's path, the commit, the file.
ReadAt = Callable[[Path, str, Path], bytes]


def _refuse_repeated(documents: Sequence[RequirementsReader]) -> None:
    """Refuse a requirement that two documents supply, naming each one and both exports.

    The graph builder refuses a repeated identifier too, but it does not know the
    documents.

    :implements: SEG-SREQ-443
    """
    first: dict[str, Path] = {}
    repeated = []
    for document in documents:
        for identifier in document.identifiers():
            if identifier in first:
                repeated.append(f"{identifier}: {first[identifier]} and {document.export}")
            else:
                first[identifier] = document.export
    if repeated:
        raise SourceError(
            _exports.itemized(
                f"{len(repeated)} requirement(s) come from two requirement exports", repeated
            )
        )


def from_config(
    config: Config, *, runs: Sequence[str] = (), read_at: ReadAt | None = None
) -> RecordSource:
    """The producer the configuration describes, or a refusal.

    ``runs`` are the names of the verification runs to read. With none, no run is
    read and the stream holds no test evidence. With some, one outcome extractor
    over all of them is chained after the readers. ``read_at`` reads the files of a
    repository for which the configuration names a commit.

    :implements: SEG-SREQ-229
    :implements: SEG-SREQ-235

    Raises :class:`~affirmatrix.sources.SourceError` when the configuration has no
    locator, when an input that is needed has no location, when runs are named
    without a locator of test specifications, when the runs tested more than
    one repository, when two requirement exports supply one requirement, and (from the
    readers) when an input cannot be read.
    """
    locators = config.locators
    if runs and not locators.test_specifications:
        raise SourceError(
            "a verification run is to be read, but 'records' has no entry for "
            "TestSpecification; a result maps to a test specification through it"
        )
    if not (locators.requirements or locators.implementations or locators.test_specifications):
        raise SourceError(
            "the configuration has no entry in 'records', so it names no source: give "
            f"--current, or add 'inputs' and 'records' to the {config.case} configuration"
        )
    documents = [_requirements_reader(config, locator) for locator in locators.requirements]
    _refuse_repeated(documents)
    members: list[RecordSource] = [*documents]
    implementations = [
        (
            _located_content(config, locator, ImplementationInputs),
            _placement(config, locator.repository, read_at),
        )
        for locator in locators.implementations
    ]
    specifications = [
        (
            _located_content(config, locator, SpecificationInputs),
            _placement(config, locator.repository, read_at),
        )
        for locator in locators.test_specifications
    ]
    for implementation, specification in zip_longest(
        implementations, specifications, fillvalue=(None, None)
    ):
        members.append(
            CSourceExtractor(
                implementations=implementation[0],
                specifications=specification[0],
                implementation_placement=implementation[1],
                specification_placement=specification[1],
            )
        )
    if runs:
        members.append(
            TwisterOutcomeExtractor(
                [builds.location_of(config, run) for run in runs],
                checkout=one_tested(config, runs),
                specifications=[inputs for inputs, _ in specifications],
                implementations=[inputs for inputs, _ in implementations],
            )
        )
    return ComposedProducer(members)


def one_tested(config: Config, runs: Sequence[str]) -> str:
    """The one repository that all these runs tested, or a refusal.

    :implements: SEG-SREQ-421

    An evidence package records one revision, so its runs must agree on the
    repository that the revision belongs to.
    """
    tested = config.tested(runs)
    if len(tested) != 1:
        raise SourceError(
            f"the runs {', '.join(runs)} tested more than one repository "
            f"({', '.join(tested)}), and a verdict is made at the revision of one"
        )
    return tested[0]


def _requirements_reader(config: Config, locator: RequirementsLocator) -> RequirementsReader:
    source_map = locator.source_map
    return RequirementsReader(
        export=builds.location_of(config, locator.input) / locator.export,
        types=locator.types,
        repository=locator.repository,
        source_directory=None if locator.source_folder is None else Path(locator.source_folder),
        source_map=(
            None
            if source_map is None
            else {docname: Path(path) for docname, path in source_map.items()}
        ),
        parent_field=locator.parent_field,
    )


def _located_content[InputsT: (ImplementationInputs, SpecificationInputs)](
    config: Config, locator: ContentLocator, build: type[InputsT]
) -> InputsT:
    """A content locator with its two paths on this machine."""
    base = builds.location_of(config, locator.input)
    narrowed = {"need_ids": locator.need_ids} if build is ImplementationInputs else {}
    return build(
        export=base / locator.export,
        doxygen=base / locator.doxygen,
        types=locator.types,
        doxygen_prefix=locator.doxygen_prefix,
        path_root=locator.path_root,
        **narrowed,
    )


def _placement(config: Config, name: str, read_at: ReadAt | None) -> Placement:
    """The repository that holds the code of a locator, with its path.

    :implements: SEG-SREQ-420
    """
    root = builds.location_of(config, name)
    commit = config.commits.get(name)
    if commit is None:
        return Placement(name, root)
    if read_at is None:
        raise SourceError(f"the repository {name} is to be read at {commit}, and nothing reads it")
    return Placement(name, root, functools.partial(read_at, root, commit))


__all__ = [
    "ComposedProducer",
    "documentation_builds",
    "evidence_bundles",
    "from_config",
    "one_tested",
]
