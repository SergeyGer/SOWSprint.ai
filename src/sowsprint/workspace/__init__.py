"""Workspace review & approval for Scenario B (Phase 5.15C).

Public surface:

* :func:`get_workspace_config` — env-configured, isolated Scenario B store locations;
* :class:`WorkspaceService` — gate, human decisions, digest binding and provisioning separation;
* :mod:`sowsprint.workspace.revisions` — one canonical user-facing revision numbering;
* :mod:`sowsprint.workspace.status` — transparent backend-to-business status mapping and reasons;
* :mod:`sowsprint.workspace.synthetic` — clearly-labelled isolated test states.
"""

from .config import WorkspaceConfig, describe_config, get_workspace_config
from .publication import (
    AuditTrailVerification,
    PublicationCode,
    WorkspacePublicationDecision,
    evaluate_workspace_publication,
    legacy_chainlit_approval_blocked,
)
from .revisions import (
    describe_mapping,
    internal_document_index,
    revision_label,
    user_facing_from_document_index,
    user_facing_revision,
    validate_revision_mapping,
)
from .roles import (
    ALL_WORKSPACE_ROLES,
    OWNER_DEMO_ROLES,
    WorkspacePermission,
    WorkspacePermissionError,
    WorkspaceRole,
    describe_account_roles,
    has_permission,
    parse_workspace_roles,
    role_matrix,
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
    "ALL_WORKSPACE_ROLES",
    "APPROVED",
    "AWAITING_CLARIFICATION",
    "AWAITING_PROVISIONING_CONFIRMATION",
    "BUSINESS_STATUS_LABELS",
    "CHANGES_REQUESTED",
    "CORRECTIONS_APPLIED",
    "OWNER_DEMO_ROLES",
    "PROVISIONING_DESTINATIONS",
    "READY_FOR_APPROVAL",
    "REVIEW_REQUIRED",
    "AuditTrailVerification",
    "BackendState",
    "GateResult",
    "PublicationCode",
    "WorkspaceCase",
    "WorkspaceConfig",
    "WorkspacePermission",
    "WorkspacePermissionError",
    "WorkspacePublicationDecision",
    "WorkspaceRole",
    "WorkspaceService",
    "business_status",
    "describe_account_roles",
    "describe_config",
    "describe_mapping",
    "evaluate_gate",
    "evaluate_workspace_publication",
    "final_status_reason",
    "get_workspace_config",
    "has_permission",
    "internal_document_index",
    "legacy_chainlit_approval_blocked",
    "parse_workspace_roles",
    "revision_label",
    "role_matrix",
    "user_facing_from_document_index",
    "user_facing_revision",
    "validate_revision_mapping",
]
