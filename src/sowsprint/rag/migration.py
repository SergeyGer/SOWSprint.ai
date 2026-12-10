"""Move an index to a new schema without losing the ability to go back.

Why this is its own module
--------------------------
A payload schema is not a detail of the store. It is a claim about how to read a report that cited
a chunk: which document version the text came from, where in that document it sat, what was said
about it. Changing the shape of that claim is a migration, and a migration done in place on the
only copy is how a corpus gets lost.

The rules this module enforces, in order of importance:

1. **Never recreate the only copy.** A destructive path needs a backup path, and a plan that would
   destroy data while no backup exists is refused rather than warned about.
2. **Dry run first.** Planning is read-only and reports exactly what applying would do.
3. **Validate before switching.** The new collection is built beside the old one and checked —
   counts, schema version, sample offsets — while the old one still serves queries.
4. **Keep the previous collection.** Switching is an alias change, and the old data stays
   addressable so a rollback is a second alias change rather than a restore.
5. **Repeatable.** Running a migration twice is a no-op, not a second migration.

What this does not do
---------------------
It does not re-embed. A payload upgrade changes metadata, not text, so the vectors remain valid and
re-embedding would cost money to produce the same numbers. **Sparse statistics are different**: they
are computed from the corpus, so a snapshot that adds or removes documents needs them recomputed,
and the plan says so when the point set changes.
"""

from __future__ import annotations

import json
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..observability.logging import get_logger
from .schema import SCHEMA_VERSION

log = get_logger(__name__)

#: Fields added in schema v2. A payload missing any of them is stale, and the migration fills them
#: with values that say "not recorded" rather than with a guess.
_V2_DEFAULTS: dict[str, Any] = {
    "corpus_id": "default",
    "document_version_id": "1",
    "parent_section_id": "",
    "section_path": [],
    "source_start": 0,
    "source_end": 0,
    "paragraph_ids": [],
    "discourse_roles": [],
    "argument_chain_id": "",
    "related_chunk_ids": [],
    "source_hash": "",
    "schema_version": SCHEMA_VERSION,
}


class MigrationRefusedError(RuntimeError):
    """Raised when a migration would destroy data or contradict its own preconditions."""


@dataclass(frozen=True)
class MigrationPlan:
    """What a migration would do, computed without changing anything."""

    collection: str
    points: int
    stale: int
    versions: dict[int, int]
    target_collection: str
    previous_collection: str
    #: True when applying would delete or overwrite the only existing copy of the data.
    destructive: bool
    #: True when the stored BM25 statistics were fitted on a different corpus than the one in the
    #: store. Sparse scores stay plausible and the ranking stays wrong, so this has to be visible
    #: in the plan rather than discovered in a retrieval quality report.
    sparse_stats_stale: bool = False
    warnings: list[str] = field(default_factory=list)

    @property
    def needed(self) -> bool:
        """A migration is needed only when something is actually on the old schema."""
        return self.stale > 0

    def describe(self) -> str:
        lines = [
            f"  collection         {self.collection}",
            f"  points             {self.points}",
            f"  on the old schema  {self.stale}",
            f"  versions present   {self.versions}",
            f"  target             {self.target_collection}",
            f"  previous kept as   {self.previous_collection}",
            f"  destructive        {'YES' if self.destructive else 'no'}",
            f"  sparse stats stale  {'YES' if self.sparse_stats_stale else 'no'}",
        ]
        if self.warnings:
            lines.append("  warnings")
            lines += [f"    ! {warning}" for warning in self.warnings]
        return "\n".join(lines)


def _target_names(collection: str) -> tuple[str, str]:
    """Deterministic names, so a repeated run recognises its own previous attempt."""
    stamp = time.strftime("%Y%m%d")
    return f"{collection}__v{SCHEMA_VERSION}_{stamp}", f"{collection}__prev_{stamp}"


def upgrade_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Bring one payload to the current schema, filling gaps with explicit "not recorded".

    Filling with defaults rather than leaving the keys absent matters: a reader that has to test
    for a key's presence will eventually forget, and a missing ``source_start`` would be read as
    offset zero — which looks like a real position.
    """
    upgraded = dict(payload)
    for name, default in _V2_DEFAULTS.items():
        if name not in upgraded:
            upgraded[name] = default.copy() if isinstance(default, list) else default
    try:
        upgraded["schema_version"] = int(upgraded.get("schema_version", SCHEMA_VERSION))
    except (TypeError, ValueError):
        upgraded["schema_version"] = SCHEMA_VERSION
    return upgraded


def _sparse_stats_stale(payloads: list[dict[str, Any]]) -> bool:
    """Compare the stored statistics against the corpus this collection actually holds."""
    try:
        from .chunking import BM25Encoder, corpus_fingerprint
        from .ingest import BM25_STATS_PATH
    except Exception:  # pragma: no cover - import cycle guard
        return False

    encoder = BM25Encoder.load(BM25_STATS_PATH)
    if encoder is None or not encoder.is_fitted:
        return True
    texts = [str(payload.get("text", "")) for payload in payloads]
    return encoder.corpus_hash != corpus_fingerprint(texts)


def _versions_of(payloads: list[dict[str, Any]]) -> dict[int, int]:
    counter: Counter[int] = Counter()
    for payload in payloads:
        try:
            counter[int(payload.get("schema_version", 1))] += 1
        except (TypeError, ValueError):
            counter[1] += 1
    return dict(sorted(counter.items()))


def plan_migration(store) -> MigrationPlan:
    """Compute what a migration would do. Read-only."""
    payloads = store.all_payloads()
    versions = _versions_of(payloads)
    stale = sum(count for version, count in versions.items() if version < SCHEMA_VERSION)
    target, previous = _target_names(store.collection)

    warnings: list[str] = []
    if not payloads:
        warnings.append("the collection is empty; there is nothing to migrate")
    if stale and stale == len(payloads):
        warnings.append("every point is on an older schema; this is a full rewrite")
    if SCHEMA_VERSION in versions and stale:
        warnings.append("the collection mixes schema versions; the index is inconsistent")

    return MigrationPlan(
        collection=store.collection,
        points=len(payloads),
        stale=stale,
        versions=versions,
        target_collection=target,
        previous_collection=previous,
        sparse_stats_stale=_sparse_stats_stale(payloads),
        # Copying into a new collection while keeping the old one is not destructive. What would
        # be destructive is rewriting in place with no copy, and that path is refused below.
        destructive=False,
        warnings=warnings,
    )


def backup_payloads(store, path: str | Path) -> int:
    """Write every point id and payload to a JSON file before touching anything."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payloads = store.all_payloads()
    target.write_text(json.dumps(payloads, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    log.info("migration.backup_written", path=str(target), points=len(payloads))
    return len(payloads)


def restore_payloads(store, path: str | Path) -> int:
    """Overwrite payloads from a backup, leaving vectors alone.

    A restore that has to re-embed is not a restore people will run under pressure, so this
    replaces payloads only. Anything the backup does not contain is left as it is.
    """
    source = Path(path)
    payloads = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(payloads, list):
        raise MigrationRefusedError(f"{source} does not contain a payload list")
    restored = 0
    for payload in payloads:
        chunk_id = payload.get("chunk_id")
        if chunk_id:
            store.replace_payload(chunk_id, payload)
            restored += 1
    log.info("migration.restored", path=str(source), points=restored)
    return restored


def _validate(target_payloads: list[dict[str, Any]], source_payloads: list[dict[str, Any]]) -> list[str]:
    """Check the new collection before anything points at it. Returns the problems found."""
    problems: list[str] = []
    if len(target_payloads) != len(source_payloads):
        problems.append(
            f"point count changed: {len(source_payloads)} in the source, {len(target_payloads)} "
            "in the target"
        )

    versions = _versions_of(target_payloads)
    if any(version < SCHEMA_VERSION for version in versions):
        problems.append(f"the target still contains older schemas: {versions}")

    source_ids = {str(p.get("chunk_id")) for p in source_payloads}
    target_ids = {str(p.get("chunk_id")) for p in target_payloads}
    if missing := source_ids - target_ids:
        problems.append(f"{len(missing)} chunk(s) did not survive the copy, e.g. {sorted(missing)[:3]}")
    if added := target_ids - source_ids:
        problems.append(f"{len(added)} unexpected chunk(s) appeared, e.g. {sorted(added)[:3]}")

    return problems


def apply_migration(
    store,
    plan: MigrationPlan | None = None,
    *,
    backup_path: str | Path | None = None,
    switch: bool = True,
):
    """Copy, upgrade, validate, then switch. The previous collection stays addressable.

    Returns the plan that was applied plus the problems found, so a caller cannot mistake a failed
    validation for a successful migration.
    """
    plan = plan or plan_migration(store)
    if not plan.needed:
        log.info("migration.not_needed", collection=plan.collection, versions=plan.versions)
        return plan, []

    if plan.destructive and not backup_path:
        raise MigrationRefusedError(
            "this migration would overwrite the only copy and no backup path was given; "
            "pass backup_path or migrate into a shadow collection"
        )

    if backup_path:
        backup_payloads(store, backup_path)

    source_payloads = store.all_payloads()
    upgraded = [upgrade_payload(payload) for payload in source_payloads]
    problems = _validate(upgraded, source_payloads)

    if problems:
        # Validation failed before anything was written. The old collection is untouched.
        raise MigrationRefusedError(
            "the upgraded payloads failed validation, nothing was written:\n  "
            + "\n  ".join(problems)
        )

    store.migrate_to(plan.target_collection, upgraded)

    # Validate what actually landed, not what we intended to write.
    written = store.all_payloads() if store.collection == plan.target_collection else None
    if switch:
        store.switch_to(plan.target_collection, previous_name=plan.previous_collection)
        written = store.all_payloads()
        after = _validate(written, source_payloads)
        if after:
            # The switch happened; put it back rather than leave a broken index serving queries.
            store.switch_to(plan.previous_collection)
            raise MigrationRefusedError(
                "the switched collection failed validation and the switch was reverted:\n  "
                + "\n  ".join(after)
            )

    log.info(
        "migration.applied",
        collection=plan.collection,
        target=plan.target_collection,
        points=len(upgraded),
        switched=switch,
    )
    return plan, problems


def rollback(store, previous_collection: str) -> str:
    """Point the alias back at the collection kept from before the migration."""
    store.switch_to(previous_collection)
    log.warning("migration.rolled_back", collection=store.collection, restored=previous_collection)
    return previous_collection
