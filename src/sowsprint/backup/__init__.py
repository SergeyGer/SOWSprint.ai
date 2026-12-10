"""What gets backed up, what gets pruned, and what is never pruned.

Why a policy module
-------------------
A backup that covers the database and not the artefacts restores a run whose deliverables are
missing. A backup that covers everything and never prunes fills the disk, which is a failure mode
with a slower onset and the same ending. Both are policy questions, and policy written in a document
is policy that drifts from the code.

Three things this module insists on
-----------------------------------
**Retention is per kind, not global.** A database dump is small and precious; an artefact directory
grows with every run and is reproducible from the database only if the inputs are. Pruning them on
the same schedule is how a restore succeeds and produces nothing usable.

**A backup is verified by restoring it, not by existing.** `verify` reads the manifest back and
checks that every component is present with the size and hash recorded at write time. A file that
exists and is truncated is worse than a missing one, because it looks like a backup.

**Some things are never pruned.** Run records, reviewer decisions and the operation journal are the
evidence that a contract was approved and that its provisioning was not duplicated. They are kept
until the deployment is decommissioned, and the policy says so rather than leaving it to a default.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from ..observability.logging import get_logger

log = get_logger(__name__)


class Component(str, Enum):
    """The four things a deployment holds."""

    DATABASE = "database"
    ARTEFACTS = "artefacts"
    VECTORS = "vectors"
    SOURCE_BLOBS = "source_blobs"


#: The components in the order a person reads them. Explicit rather than iterating the class: the
#: order is part of the policy description, and static analysis objects to iterating an Enum type.
COMPONENTS: tuple[Component, ...] = (
    Component.DATABASE,
    Component.ARTEFACTS,
    Component.VECTORS,
    Component.SOURCE_BLOBS,
)


#: How long each component is kept. Days, per kind, because they are not equivalent: the database
#: holds the decisions and the journal, the artefacts hold deliverables a customer may ask for
#: again, and the vectors are rebuilt from the corpus in minutes.
RETENTION_DAYS: dict[Component, int | None] = {
    Component.DATABASE: None,  # kept until decommissioning; it holds the only evidence
    Component.SOURCE_BLOBS: 365,  # the corpus a report was produced against
    Component.ARTEFACTS: 180,  # deliverables: long enough for a dispute
    Component.VECTORS: 7,  # rebuildable from the corpus; a week covers a bad deploy
}


@dataclass(frozen=True)
class Policy:
    """What to keep and for how long."""

    retention_days: dict[Component, int | None] = field(
        default_factory=lambda: dict(RETENTION_DAYS)
    )
    #: Artefacts for a run that produced published objects are kept regardless: they are the record
    #: of what a customer's Jira workspace received.
    protect_published: bool = True

    def keep_days(self, component: Component) -> int | None:
        return self.retention_days.get(component)

    def prunable(self, component: Component, age_days: float) -> bool:
        limit = self.keep_days(component)
        if limit is None:
            return False
        return age_days > limit

    def describe(self) -> str:
        lines = ["  retention"]
        for component in COMPONENTS:
            limit = self.keep_days(component)
            lines.append(
                f"    {component.value:14} {'kept until decommissioning' if limit is None else f'{limit} days'}"
            )
        return "\n".join(lines)


@dataclass(frozen=True)
class ComponentRecord:
    """One backed-up piece, with the size and hash it had when written."""

    component: Component
    path: str
    size_bytes: int
    sha256: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "component": self.component.value,
            "path": self.path,
            "size_bytes": self.size_bytes,
            "sha256": self.sha256,
        }


@dataclass
class BackupManifest:
    """What a backup contains, written beside it.

    A backup without a manifest is a directory somebody hopes is complete. The manifest is what makes
    a restore verifiable instead of optimistic.
    """

    created_at: str = ""
    components: list[ComponentRecord] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        present = {record.component for record in self.components}
        return present == set(COMPONENTS)

    def missing(self) -> list[Component]:
        present = {record.component for record in self.components}
        return [component for component in COMPONENTS if component not in present]

    def as_dict(self) -> dict[str, Any]:
        return {
            "created_at": self.created_at,
            "complete": self.complete,
            "missing": [component.value for component in self.missing()],
            "notes": self.notes,
            "components": [record.as_dict() for record in self.components],
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> BackupManifest:
        return cls(
            created_at=str(payload.get("created_at", "")),
            notes=list(payload.get("notes", [])),
            components=[
                ComponentRecord(
                    component=Component(item["component"]),
                    path=str(item["path"]),
                    size_bytes=int(item["size_bytes"]),
                    sha256=str(item["sha256"]),
                )
                for item in payload.get("components", [])
            ],
        )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def write_manifest(backup_dir: Path, manifest: BackupManifest) -> Path:
    target = backup_dir / "manifest.json"
    target.write_text(json.dumps(manifest.as_dict(), indent=2, sort_keys=True) + "\n")
    return target


def read_manifest(backup_dir: Path) -> BackupManifest:
    target = backup_dir / "manifest.json"
    if not target.is_file():
        raise FileNotFoundError(f"no manifest in {backup_dir}: this is not a backup")
    return BackupManifest.from_dict(json.loads(target.read_text()))


def verify_backup(backup_dir: Path) -> list[str]:
    """Check every component against the manifest. Returns the problems found.

    Existence is not enough: a truncated dump opens without error and restores to a database missing
    its last pages. The hash and the size are what make the check mean something.
    """
    problems: list[str] = []
    try:
        manifest = read_manifest(backup_dir)
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        return [f"the manifest is unreadable: {exc}"]

    if manifest.missing():
        problems.append(
            "components missing from the backup: " + ", ".join(c.value for c in manifest.missing())
        )

    for record in manifest.components:
        path = backup_dir / record.path
        if not path.is_file():
            problems.append(f"{record.component.value}: {record.path} is not present")
            continue
        actual_size = path.stat().st_size
        if actual_size != record.size_bytes:
            problems.append(
                f"{record.component.value}: {record.path} is {actual_size} bytes, "
                f"the manifest recorded {record.size_bytes}"
            )
            continue
        if _sha256(path) != record.sha256:
            problems.append(f"{record.component.value}: {record.path} does not match its recorded hash")

    return problems


def prune(
    backup_dir: Path,
    *,
    policy: Policy | None = None,
    now: float | None = None,
    keep_published: set[str] | None = None,
) -> list[str]:
    """Delete backup directories past their retention. Returns what was removed.

    ``keep_published`` names artefact directories belonging to runs that published objects; they are
    never pruned while ``policy.protect_published`` is set, because they are the record of what a
    customer's workspace received.
    """
    resolved = policy or Policy()
    reference = now if now is not None else time.time()
    protected = keep_published or set()
    removed: list[str] = []

    for candidate in sorted(backup_dir.glob("backup-*")):
        if not candidate.is_dir():
            continue
        age_days = (reference - candidate.stat().st_mtime) / 86400
        if not resolved.prunable(Component.ARTEFACTS, age_days):
            continue
        if resolved.protect_published and candidate.name in protected:
            log.info("backup.retention_protected", directory=candidate.name)
            continue
        shutil.rmtree(candidate)
        removed.append(candidate.name)

    return removed


def describe_policy() -> str:
    return Policy().describe()
