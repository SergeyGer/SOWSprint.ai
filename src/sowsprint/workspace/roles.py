"""Workspace server-side roles and permissions (Phase 5.16D).

The Workspace has four independent roles.  They are enforced by the service layer and by the approval /
publication gate, not merely by disabling controls in the browser:

=====================  =============================================================
Role                   What it may do
=====================  =============================================================
``viewer``             View the SOW, revisions, findings, clarifications and reports.
``reviewer``           Review findings, answer clarifications and register "changes requested".
``approver``           Final human Approve / Reject and answer clarifications.
``provisioning_authorizer``  The separate explicit provisioning confirmation.
=====================  =============================================================

An account may hold several roles.  The role string from the existing ``SOWSPRINT_AUTH_USERS``
configuration is parsed as a comma/semicolon/plus/pipe-separated list, for example
``viewer,reviewer,approver,provisioning_authorizer``.  Legacy single-role accounts keep their
meaning: ``approver`` means Approver, ``reviewer`` means Reviewer, and ``member``/``author``/
``admin`` are read as Viewer only.  Nothing about the owner or any person is inferred from the
environment and an unknown role grants nothing beyond the least-privileged Viewer access.

The matrix is deliberately narrow:

* a Reviewer cannot approve, even though a Reviewer can request changes;
* only Reviewer and Approver may answer clarifications (``answer_clarifications``); a Viewer
  remains read-only even when the clarification UI is reachable;
* an Approver cannot confirm provisioning without also being Provisioning Authorizer;
* a Provisioning Authorizer can confirm only after somebody has approved the exact revision;
* recording an approval is never a side effect of viewing or reviewing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum


class WorkspaceRole(str, Enum):
    VIEWER = "viewer"
    REVIEWER = "reviewer"
    APPROVER = "approver"
    PROVISIONING_AUTHORIZER = "provisioning_authorizer"


class WorkspacePermission(str, Enum):
    VIEW = "view"
    REVIEW = "review"
    APPROVE = "approve"
    REJECT = "reject"
    PROVISION = "provision"
    ANSWER_CLARIFICATIONS = "answer_clarifications"


ROLE_PERMISSIONS: dict[WorkspaceRole, frozenset[WorkspacePermission]] = {
    WorkspaceRole.VIEWER: frozenset({WorkspacePermission.VIEW}),
    WorkspaceRole.REVIEWER: frozenset(
        {
            WorkspacePermission.VIEW,
            WorkspacePermission.REVIEW,
            WorkspacePermission.REJECT,
            WorkspacePermission.ANSWER_CLARIFICATIONS,
        }
    ),
    WorkspaceRole.APPROVER: frozenset(
        {
            WorkspacePermission.VIEW,
            WorkspacePermission.REVIEW,
            WorkspacePermission.APPROVE,
            WorkspacePermission.REJECT,
            WorkspacePermission.ANSWER_CLARIFICATIONS,
        }
    ),
    WorkspaceRole.PROVISIONING_AUTHORIZER: frozenset(
        {WorkspacePermission.VIEW, WorkspacePermission.PROVISION}
    ),
}

#: Names that have always existed in the product map onto the least power that makes sense.
_LEGACY_ROLE_ALIASES: dict[str, frozenset[WorkspaceRole]] = {
    "approver": frozenset({WorkspaceRole.APPROVER}),
    "reviewer": frozenset({WorkspaceRole.REVIEWER}),
    "viewer": frozenset({WorkspaceRole.VIEWER}),
    "member": frozenset({WorkspaceRole.VIEWER}),
    "author": frozenset({WorkspaceRole.VIEWER}),
    "admin": frozenset({WorkspaceRole.VIEWER}),
    "service": frozenset(),
}

ALL_WORKSPACE_ROLES: tuple[WorkspaceRole, ...] = (
    WorkspaceRole.VIEWER,
    WorkspaceRole.REVIEWER,
    WorkspaceRole.APPROVER,
    WorkspaceRole.PROVISIONING_AUTHORIZER,
)

OWNER_DEMO_ROLES = "viewer,reviewer,approver,provisioning_authorizer"

_SPLIT = re.compile(r"[,;|+]")


class WorkspacePermissionError(PermissionError):
    """The authenticated account does not hold the Workspace role required for this action."""


def _normalise_token(token: str) -> str:
    return re.sub(r"[\s-]+", "_", token.strip().lower())


def parse_workspace_roles(raw: str | None) -> frozenset[WorkspaceRole]:
    """Parse an account role string into the Workspace roles it grants.

    Unknown tokens are ignored.  An empty or unrecognised value grants no Workspace role; the
    account can sign in to the deployment but cannot view or act in the Workspace.
    """
    text = str(raw or "").strip()
    if not text:
        return frozenset()
    if text.startswith("["):
        # A JSON list is accepted so a structured account configuration is not lost by accident.
        import json

        try:
            parsed = json.loads(text)
        except ValueError:
            parsed = []
        text = ",".join(str(item) for item in parsed) if isinstance(parsed, list) else ""
    roles: set[WorkspaceRole] = set()
    for token in _SPLIT.split(text):
        normalised = _normalise_token(token)
        if not normalised:
            continue
        if normalised in _LEGACY_ROLE_ALIASES:
            roles.update(_LEGACY_ROLE_ALIASES[normalised])
            continue
        try:
            roles.add(WorkspaceRole(normalised))
        except ValueError:
            continue
    return frozenset(roles)


def permissions_for_roles(roles: frozenset[WorkspaceRole] | set[WorkspaceRole]) -> frozenset[WorkspacePermission]:
    permissions: set[WorkspacePermission] = set()
    for role in roles:
        permissions.update(ROLE_PERMISSIONS[role])
    return frozenset(permissions)


def permissions_for_account(role_string: str | None) -> frozenset[WorkspacePermission]:
    return permissions_for_roles(parse_workspace_roles(role_string))


def has_permission(role_string: str | None, permission: WorkspacePermission | str) -> bool:
    needed = (
        permission
        if isinstance(permission, WorkspacePermission)
        else WorkspacePermission(str(permission))
    )
    return needed in permissions_for_account(role_string)


def ensure_permission(role_string: str | None, permission: WorkspacePermission | str, *, action: str) -> None:
    """Raise :class:`WorkspacePermissionError` unless the account's roles allow the action."""
    needed = (
        permission
        if isinstance(permission, WorkspacePermission)
        else WorkspacePermission(str(permission))
    )
    roles = parse_workspace_roles(role_string)
    if needed in permissions_for_roles(roles):
        return
    held = ", ".join(role.value for role in ALL_WORKSPACE_ROLES if role in roles) or "none"
    required = {
        WorkspacePermission.VIEW: "viewer",
        WorkspacePermission.REVIEW: "reviewer",
        WorkspacePermission.APPROVE: "approver",
        WorkspacePermission.REJECT: "reviewer or approver",
        WorkspacePermission.PROVISION: "provisioning_authorizer",
        WorkspacePermission.ANSWER_CLARIFICATIONS: "reviewer or approver",
    }[needed]
    raise WorkspacePermissionError(
        f"Your signed-in account cannot {action}: the Workspace permission "
        f"'{needed.value}' requires the role {required}. Roles held: {held}."
    )


@dataclass(frozen=True)
class RoleSummary:
    roles: tuple[str, ...]
    permissions: tuple[str, ...]

    def as_dict(self) -> dict[str, list[str]]:
        return {"roles": list(self.roles), "permissions": list(self.permissions)}


def describe_account_roles(role_string: str | None) -> RoleSummary:
    """Public, secret-free role summary for the screen and the report."""
    roles = parse_workspace_roles(role_string)
    return RoleSummary(
        roles=tuple(role.value for role in ALL_WORKSPACE_ROLES if role in roles),
        permissions=tuple(
            permission.value
            for permission in WorkspacePermission
            if permission in permissions_for_roles(roles)
        ),
    )


def role_matrix() -> list[dict[str, object]]:
    """Stable matrix used by tests and documentation."""
    rows: list[dict[str, object]] = []
    for role in ALL_WORKSPACE_ROLES:
        rows.append(
            {
                "role": role.value,
                "permissions": [
                    permission.value
                    for permission in WorkspacePermission
                    if permission in ROLE_PERMISSIONS[role]
                ],
            }
        )
    return rows


__all__ = [
    "ALL_WORKSPACE_ROLES",
    "OWNER_DEMO_ROLES",
    "ROLE_PERMISSIONS",
    "RoleSummary",
    "WorkspacePermission",
    "WorkspacePermissionError",
    "WorkspaceRole",
    "describe_account_roles",
    "ensure_permission",
    "has_permission",
    "parse_workspace_roles",
    "permissions_for_account",
    "permissions_for_roles",
    "role_matrix",
]
