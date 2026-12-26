"""Workspace review & approval for Scenario B (Phase 5.15C).

Public surface:

* :func:`get_workspace_config` — env-configured, isolated Scenario B store locations;
* :class:`WorkspaceService` — gate, human decisions, digest binding and provisioning separation;
* :mod:`sowsprint.workspace.revisions` — one canonical user-facing revision numbering;
* :mod:`sowsprint.workspace.status` — transparent backend-to-business status mapping and reasons;
* :mod:`sowsprint.workspace.synthetic` — clearly-labelled isolated test states.
"""

from .config import WorkspaceConfig, describe_config, get_workspace_config
from .revisions import (
    describe_mapping,
    internal_document_index,
    revision_label,
    user_facing_from_document_index,
    user_facing_revision,
    validate_revision_mapping,
)
from .service import PROVISIONING_DESTINATIONS, WorkspaceCase, WorkspaceService
from .status import (
    APPROVED,
    AWAITING_CLARIFICATION,
    AWAITING_PROVISIONING_CONFIRMATION,
    BUSINESS_STATUS_LABELS,
    CHANGES_REQUESTED,
    CORRECTIONS_APPLIED,
    READY_FOR_APPROVAL,
    REVIEW_REQUIRED,
    BackendState,
    GateResult,
    business_status,
    evaluate_gate,
    final_status_reason,
)

__all__ = [
    "APPROVED",
    "AWAITING_CLARIFICATION",
    "AWAITING_PROVISIONING_CONFIRMATION",
    "BUSINESS_STATUS_LABELS",
    "CHANGES_REQUESTED",
    "CORRECTIONS_APPLIED",
    "PROVISIONING_DESTINATIONS",
    "READY_FOR_APPROVAL",
    "REVIEW_REQUIRED",
    "BackendState",
    "GateResult",
    "WorkspaceCase",
    "WorkspaceConfig",
    "WorkspaceService",
    "business_status",
    "describe_config",
    "describe_mapping",
    "evaluate_gate",
    "final_status_reason",
    "get_workspace_config",
    "internal_document_index",
    "revision_label",
    "user_facing_from_document_index",
    "user_facing_revision",
    "validate_revision_mapping",
]
