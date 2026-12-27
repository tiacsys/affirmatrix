"""The affirmation store's refusal type.

Its own module so that layout, atomicity, serialization and validation can all
raise it without any of them importing the component's public face.
"""

from __future__ import annotations


class AffirmationStoreError(Exception):
    """The affirmation store refuses to write, or cannot read what is there.

    Named in full rather than ``StoreError``, which the would-be store already
    uses. The two stores hold opposite things — one content, one hashes and
    references — and a shared word for their failures would be the first step
    towards a shared word for them (ADR-0004).
    """


#: What a person types when the chain has a fork. Git runs the command after each commit.
RECHAIN = (
    "git fetch, and then git rebase '@{upstream}' --exec "
    "'affirmatrix case rechain --case . && git add --all && git commit --amend --no-edit'"
)


class ForkedChainError(AffirmationStoreError):
    """Two acts name the same act before them, as after two reviews at the same time.

    :implements: SEG-SREQ-460
    """

    def __init__(self, one: str, other: str, previous: str | None) -> None:
        before = "no act before them" if previous is None else f"{previous} as the act before them"
        super().__init__(
            f"the acts {one} and {other} both name {before}. Put your own unpublished acts "
            f"behind the published ones, in the folder of the case: {RECHAIN}"
        )


__all__ = ["AffirmationStoreError", "RECHAIN", "ForkedChainError"]
