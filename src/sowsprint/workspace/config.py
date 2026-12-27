"""Isolated store configuration for the Workspace review & approval flow (Phase 5.15C).

The Workspace must never silently read or write the Scenario A working stores (``data/runs.db``,
``data/clarifications.db``).  Every store it touches is resolved here, from the environment, with the
Scenario B isolated directory as the default:

==========================================  ===========================================================
Variable                                    Meaning
==========================================  ===========================================================
``SOWSPRINT_WORKSPACE_STORE_ROOT``          Optional root for an isolated workspace copy.  When set, each
                                            per-store default below resolves under this directory.
``SOWSPRINT_WORKSPACE_RUNS_DB``             Scenario B runs/revisions store (read-only from the Workspace).
``SOWSPRINT_RUN_STORE_DB``                  Alias kept for the Phase 5.14 launch instructions.
``SOWSPRINT_WORKSPACE_CLARIFICATIONS_DB``   Scenario B clarification store (read-only).
``SOWSPRINT_WORKSPACE_REVIEW_DB``           Workspace review/approval ledger (the only review DB written).
``SOWSPRINT_REVIEW_WORKFLOW_DB``            Alias kept for the Phase 5.14 launch instructions.
``SOWSPRINT_WORKSPACE_PROVISIONING_DB``     Separate provisioning-confirmation ledger (written only on an
                                            explicit human confirmation).
``SOWSPRINT_WORKSPACE_CHECKPOINT_URL``      Checkpoint store URL for runs resumed from the Workspace.
``SOWSPRINT_WORKSPACE_AUDIT_TRAIL``         Scenario B audit-trail directory (read only, for provenance).
``SOWSPRINT_WORKSPACE_LABEL``               Label shown above the review screens, e.g.
                                            ``SYNTHETIC TEST STATE — not a real approval``.
==========================================  ===========================================================

No variable above has a key, password or token: what is resolved here is locations, never credentials.
Authentication credentials continue to come from the existing ``SOWSPRINT_AUTH_*`` settings.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

#: Default root of the private Scenario B outcome store (never the Scenario A ``data/`` stores).
DEFAULT_SCENARIO_B_ROOT = Path("data") / "scenario_b_live"
#: Marker file written by the synthetic-fixture builder.
SYNTHETIC_MARKER = "SYNTHETIC_TEST_STATE"
#: Marker file an operator can place in a snapshot root to declare it read-only.  Clarification
#: answers are then refused server-side and the UI points at the working form instead.
READ_ONLY_COPY_MARKER = "READ_ONLY_COPY"
#: Optional loopback URL of the working Workspace deployment, shown on a read-only copy.
WORKING_FORM_URL_ENV = "SOWSPRINT_WORKSPACE_WORKING_URL"
#: Default label for a store carrying the marker.
SYNTHETIC_LABEL = "SYNTHETIC TEST STATE"


def _first_env(*names: str) -> str:
    for name in names:
        value = (os.environ.get(name) or "").strip()
        if value:
            return value
    return ""


@dataclass(frozen=True)
class WorkspaceConfig:
    """Resolved Workspace store locations and presentation label."""

    store_root: Path | None
    runs_db: Path
    clarifications_db: Path
    review_db: Path
    provisioning_db: Path
    checkpoint_url: str
    audit_trail: Path
    label: str
    synthetic: bool

    @property
    def is_isolated_copy(self) -> bool:
        """True when the operator pointed the Workspace at its own store root."""
        return self.store_root is not None

    @property
    def marker(self) -> bool:
        """True when the store root carries the synthetic-fixture marker."""
        return any((path / SYNTHETIC_MARKER).exists() for path in self._marker_roots())

    @property
    def read_only(self) -> bool:
        """True when the operator declared this Workspace copy read-only for clarification answers."""
        flag = (os.environ.get("SOWSPRINT_WORKSPACE_READ_ONLY") or "").strip().lower()
        if flag in {"1", "true", "yes", "on"}:
            return True
        return any((path / READ_ONLY_COPY_MARKER).exists() for path in self._marker_roots())

    def working_form_url(self) -> str:
        """Optional operator-supplied URL of the working form (never used for an external call)."""
        return (os.environ.get(WORKING_FORM_URL_ENV) or "").strip()

    def _marker_roots(self) -> tuple[Path, ...]:
        roots: list[Path] = []
        if self.store_root is not None:
            roots.append(self.store_root)
        for path in (self.runs_db.parent, self.clarifications_db.parent, self.review_db.parent):
            if path not in roots:
                roots.append(path)
        return tuple(roots)


def get_workspace_config() -> WorkspaceConfig:
    """Resolve the Workspace stores from the environment.

    Resolution order for each store: its dedicated variable, then the documented alias, then the
    isolated-copy root, then the Scenario B directory.  A generic Scenario A variable such as
    ``SOWSPRINT_STATE_STORE_URL`` or ``SOWSPRINT_CLARIFICATION_DB`` is deliberately **not** consulted,
    so pointing the Workspace at the Scenario B stores cannot accidentally read Scenario A data.
    """
    root_text = _first_env("SOWSPRINT_WORKSPACE_STORE_ROOT")
    root = Path(root_text) if root_text else None
    base = root or DEFAULT_SCENARIO_B_ROOT

    runs_db = Path(
        _first_env("SOWSPRINT_WORKSPACE_RUNS_DB", "SOWSPRINT_RUN_STORE_DB") or base / "runs.db"
    )
    clarifications_db = Path(
        _first_env("SOWSPRINT_WORKSPACE_CLARIFICATIONS_DB") or base / "clarifications.db"
    )
    review_db = Path(
        _first_env("SOWSPRINT_WORKSPACE_REVIEW_DB", "SOWSPRINT_REVIEW_WORKFLOW_DB")
        or base / "review_workflow.db"
    )
    provisioning_db = Path(
        _first_env("SOWSPRINT_WORKSPACE_PROVISIONING_DB") or base / "provisioning.db"
    )
    audit_trail = Path(_first_env("SOWSPRINT_WORKSPACE_AUDIT_TRAIL") or base / "audit-trail")
    checkpoint_url = _first_env("SOWSPRINT_WORKSPACE_CHECKPOINT_URL") or (
        f"sqlite:///{base / 'checkpoints.db'}"
    )
    label = _first_env("SOWSPRINT_WORKSPACE_LABEL")
    config = WorkspaceConfig(
        store_root=root,
        runs_db=runs_db,
        clarifications_db=clarifications_db,
        review_db=review_db,
        provisioning_db=provisioning_db,
        checkpoint_url=checkpoint_url,
        audit_trail=audit_trail,
        label=label,
        synthetic=False,
    )
    synthetic = config.marker or label.upper().startswith(SYNTHETIC_LABEL)
    if synthetic and not label:
        label = SYNTHETIC_LABEL
    return WorkspaceConfig(
        store_root=config.store_root,
        runs_db=config.runs_db,
        clarifications_db=config.clarifications_db,
        review_db=config.review_db,
        provisioning_db=config.provisioning_db,
        checkpoint_url=config.checkpoint_url,
        audit_trail=config.audit_trail,
        label=label,
        synthetic=synthetic,
    )


def describe_config(config: WorkspaceConfig) -> dict[str, str | bool | None]:
    """A secret-free summary for the report and the application footer."""
    return {
        "store_root": str(config.store_root) if config.store_root else None,
        "runs_db": str(config.runs_db),
        "clarifications_db": str(config.clarifications_db),
        "review_db": str(config.review_db),
        "provisioning_db": str(config.provisioning_db),
        "checkpoint_url": config.checkpoint_url,
        "audit_trail": str(config.audit_trail),
        "label": config.label,
        "synthetic": config.synthetic,
        "isolated_copy": config.is_isolated_copy,
        "read_only": config.read_only,
    }
