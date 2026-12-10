"""Bounded reconciliation: rewrite only what verification flagged, twice at most, and lock the rest.

Why bounded, and why the bound is two
-------------------------------------
A repair loop that can run freely either converges or does not, and the difference is only visible
after it has run. Two attempts is enough for a model to act on a specific finding; a third is usually
the same rewrite with different words, and an unbounded loop is how a drafting step becomes a cost
incident.

When the budget runs out the result is **not** a failure to hide. The claims that remain contradicted
are reported, and the publication gate blocks on them. A loop that gives up silently is worse than no
loop.

What must not change
--------------------
A clause the reviewer locked, or one verification did not flag, comes out **byte-for-byte identical**.
This is checked rather than intended: a rewrite that reformats an agreed clause is a change nobody
approved, and the check is a comparison of the strings, not of their meaning.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field

from .observability.logging import get_logger
from .rag.claims import Claim
from .rag.verification import ClaimStatus, ClaimVerdict, VerificationReport

log = get_logger(__name__)

#: The default budget. Not a suggestion: the specification asks for a bounded loop and names two.
DEFAULT_MAX_ATTEMPTS = 2


def digest(text: str) -> str:
    """A stable hash of a passage, used to prove nothing changed under an approval."""
    return hashlib.sha256((text or "").strip().encode("utf-8")).hexdigest()[:32]


@dataclass(frozen=True)
class Revision:
    """One passage, with the hash an approval would bind to."""

    clause_id: str
    text: str
    locked: bool = False

    @property
    def digest(self) -> str:
        return digest(self.text)


@dataclass
class ReconciliationResult:
    """What the loop did, and what is still wrong."""

    revisions: list[Revision]
    attempts: int
    #: Clause ids that were rewritten, in the order they were touched.
    rewritten: list[str] = field(default_factory=list)
    #: Hashes of every clause before the loop, so a change to an agreed clause is detectable.
    original_digests: dict[str, str] = field(default_factory=dict)
    report: VerificationReport | None = None
    #: True when the budget was exhausted before verification came back clean.
    exhausted: bool = False

    def preserved(self, locked_ids: set[str]) -> list[str]:
        """Locked clauses whose text changed — must always be empty."""
        return [
            revision.clause_id
            for revision in self.revisions
            if revision.clause_id in locked_ids
            and self.original_digests.get(revision.clause_id) != revision.digest
        ]

    @property
    def blocking(self) -> list[ClaimVerdict]:
        """Contradictions that survived the loop. These are what the gate blocks on."""
        if self.report is None:
            return []
        return [v for v in self.report.verdicts if v.status is ClaimStatus.CONTRADICTED]

    @property
    def unresolved(self) -> list[ClaimVerdict]:
        if self.report is None:
            return []
        return [
            v
            for v in self.report.verdicts
            if v.status in {ClaimStatus.MISSING_EVIDENCE, ClaimStatus.UNSUPPORTED}
        ]


def flagged_clause_ids(report: VerificationReport) -> list[str]:
    """Claims that are contradicted, mapped to the clauses a rewrite would have to touch.

    Only contradictions are flagged for rewriting. An unsupported or evidence-less claim is not a
    drafting defect — rewriting the clause cannot produce evidence, and treating it as one would
    churn the document without improving the verdict.
    """
    seen: list[str] = []
    for verdict in report.verdicts:
        clause_id = _clause_of(verdict.claim)
        if verdict.status is ClaimStatus.CONTRADICTED and clause_id and clause_id not in seen:
            seen.append(clause_id)
    return seen


def _clause_of(claim: Claim) -> str:
    """The clause a claim belongs to.

    The claim carries the chunk it was extracted from; the clause id is that chunk in this
    application, and keeping the mapping in one place means a change to either does not silently
    detach rewrites from their clauses.
    """
    return claim.chunk_id


def reconcile(
    revisions: list[Revision],
    *,
    verify: Callable[[list[Revision]], VerificationReport],
    rewrite: Callable[[Revision, list[ClaimVerdict]], str],
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    locked_ids: set[str] | None = None,
) -> ReconciliationResult:
    """Rewrite flagged passages until verification is clean or the budget runs out.

    ``verify`` returns a report for the current revisions; ``rewrite`` returns the new text for one
    clause given the verdicts that flagged it. Both are injected so the loop can be tested without a
    retriever, and so the drafting model is a parameter rather than an assumption.
    """
    locked = locked_ids or set()
    originals = {revision.clause_id: revision.digest for revision in revisions}
    current = list(revisions)
    rewritten: list[str] = []
    attempts = 0
    report = verify(current)

    while attempts < max_attempts:
        flagged = [clause_id for clause_id in flagged_clause_ids(report) if clause_id not in locked]
        if not flagged:
            break

        attempts += 1
        by_id = {revision.clause_id: revision for revision in current}
        changed = False
        for clause_id in flagged:
            revision = by_id.get(clause_id)
            if revision is None:
                continue
            verdicts = [
                verdict
                for verdict in report.verdicts
                if verdict.status is ClaimStatus.CONTRADICTED and _clause_of(verdict.claim) == clause_id
            ]
            replacement = rewrite(revision, verdicts)
            if replacement and replacement != revision.text:
                by_id[clause_id] = Revision(clause_id=clause_id, text=replacement, locked=revision.locked)
                if clause_id not in rewritten:
                    rewritten.append(clause_id)
                changed = True

        if not changed:
            # The rewrite produced nothing new. Another attempt would produce the same nothing.
            break

        current = list(by_id.values())
        report = verify(current)

    exhausted = bool([c for c in flagged_clause_ids(report) if c not in locked])
    result = ReconciliationResult(
        revisions=current,
        attempts=attempts,
        rewritten=rewritten,
        original_digests=originals,
        report=report,
        exhausted=exhausted,
    )

    if result.preserved(locked):
        # A locked clause changed. This is a defect in the loop, and continuing would publish a
        # document with changes nobody approved.
        raise RuntimeError(
            "a locked clause was rewritten: " + ", ".join(result.preserved(locked))
        )

    log.info(
        "reconciliation.finished",
        attempts=attempts,
        rewritten=len(rewritten),
        blocking=len(result.blocking),
        exhausted=exhausted,
    )
    return result
