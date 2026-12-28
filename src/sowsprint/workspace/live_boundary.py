"""Fail-closed gate for live provisioning of Workspace-managed runs (Issue #449 remediation).

Finding F-1 of the independent verification: the live ``ToolExecutor``, the legacy
``scripts/workspace_provision.py`` and the graph nodes checked legacy review state plus only a raw
``ProvisioningLedger`` row.  They ignored the Workspace session-bound approval and provisioning
proof and the publication-eligibility gate.

For a run that has a saved revision in the Workspace store ("Workspace-managed"), live provisioning
is now authorised only by :func:`evaluate_workspace_publication` with
``require_provisioning=True``: the current revision/digest must match, the approval and the separate
provisioning confirmation must carry trusted, unexpired, server-verifiable session proofs, and the
whole audit trail must verify.  A raw/legacy ledger row can never satisfy this gate.

Non-Workspace runs keep the historical Scenario A path; this module deliberately does not claim
anything about them.  The legacy provisioning script disables its live path for both classes until a
session-bound integration is wired.
"""

from __future__ import annotations

from dataclasses import dataclass

from .auth_context import ServerAuthContext
from .config import WorkspaceConfig, get_workspace_config
from .publication import WorkspacePublicationDecision, evaluate_workspace_publication
from .store import WorkspaceReader, WorkspaceStoreError

#: Stable refusal codes for the live provisioning boundary.
NOT_WORKSPACE_MANAGED = "not_workspace_managed"
WORKSPACE_STORE_UNREADABLE = "workspace_store_unreadable"
WORKSPACE_REVISION_REQUIRED = "workspace_revision_required"


@dataclass(frozen=True)
class LiveProvisioningDecision:
    """The live-boundary authorisation decision for a Workspace-managed run."""

    managed: bool
    allowed: bool
    code: str
    reason: str
    revision_number: int | None = None
    snapshot_digest: str = ""
    publication: WorkspacePublicationDecision | None = None

    def as_dict(self) -> dict:
        return {
            "managed": self.managed,
            "allowed": self.allowed,
            "code": self.code,
            "reason": self.reason,
            "revision_number": self.revision_number,
            "snapshot_digest": self.snapshot_digest,
            "publication": self.publication.as_dict() if self.publication is not None else None,
        }


def workspace_run_managed(
    run_id: str, config: WorkspaceConfig | None = None
) -> tuple[bool, str]:
    """Return ``(managed, error)`` for a run id.

    A run is Workspace-managed when the configured Workspace runs store exists and contains at least
    one saved revision for that run.  If the store exists but is unreadable we return ``managed=True``
    with an error so a live boundary fails closed rather than silently falling back to legacy state.
    """
    target = (run_id or "").strip()
    if not target:
        return False, ""
    workspace_config = config or get_workspace_config()
    path = workspace_config.runs_db
    if not path.exists():
        return False, ""
    try:
        revisions = WorkspaceReader(workspace_config).revisions()
    except WorkspaceStoreError as exc:
        return True, str(exc)
    except Exception as exc:  # pragma: no cover - defensive: never fail open
        return True, f"the Workspace runs store could not be read ({type(exc).__name__})"
    return any(revision.run_id == target for revision in revisions), ""


def evaluate_workspace_live_gate(
    run_id: str,
    *,
    revision: str = "",
    require_provisioning: bool = True,
    config: WorkspaceConfig | None = None,
    auth_context: ServerAuthContext | None = None,
) -> LiveProvisioningDecision:
    """Evaluate the trusted Workspace gate for a live provisioning boundary.

    ``revision`` is the snapshot digest the caller is about to provision.  It must be the current
    latest revision in the Workspace store; an empty or stale digest is refused.  This function
    makes no external call and does not write any store.
    """
    workspace_config = config or get_workspace_config()
    managed, error = workspace_run_managed(run_id, workspace_config)
    if error:
        return LiveProvisioningDecision(
            managed=True,
            allowed=False,
            code=WORKSPACE_STORE_UNREADABLE,
            reason=f"the Workspace store holding this run cannot be verified: {error}",
        )
    if not managed:
        return LiveProvisioningDecision(
            managed=False,
            allowed=False,
            code=NOT_WORKSPACE_MANAGED,
            reason=f"run {run_id!r} is not managed by the configured Workspace store",
        )
    digest = (revision or "").strip()
    if not digest:
        return LiveProvisioningDecision(
            managed=True,
            allowed=False,
            code=WORKSPACE_REVISION_REQUIRED,
            reason=(
                "a Workspace-managed live provisioning request must name the exact current snapshot "
                "digest; the ledger proof is bound to it"
            ),
        )
    publication = evaluate_workspace_publication(
        workspace_config,
        run_id=run_id,
        snapshot_digest=digest,
        require_provisioning=require_provisioning,
        auth_context=auth_context,
    )
    return LiveProvisioningDecision(
        managed=True,
        allowed=publication.allowed,
        code=publication.code,
        reason=publication.reason,
        revision_number=publication.revision_number,
        snapshot_digest=publication.snapshot_digest,
        publication=publication,
    )


__all__ = [
    "NOT_WORKSPACE_MANAGED",
    "WORKSPACE_REVISION_REQUIRED",
    "WORKSPACE_STORE_UNREADABLE",
    "LiveProvisioningDecision",
    "evaluate_workspace_live_gate",
    "workspace_run_managed",
]
