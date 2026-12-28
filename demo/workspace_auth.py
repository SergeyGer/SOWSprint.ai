"""Signed-in identity for the Workspace screens (Phase 5.15C).

The existing ``SOWSPRINT_AUTH_*`` configuration and :class:`sowsprint.security.Authenticator` are reused.
The Workspace never assumes a name: an approval/rejection uses the identifier of the authenticated
session, and a deployment with authentication disabled (or an anonymous session) has no identity, so the
application-level gate refuses the decision.  A hard-coded reviewer fallback is never used.

Issue #449: a successful password sign-in also asks the server-side
:class:`sowsprint.workspace.auth_session.WorkspaceSessionStore` for a short-lived session token bound
to the account's trusted roles.  The token is kept only in Streamlit server-side session state and is
presented to the Workspace service on every write; the service validates it and resolves the actor and
roles from the token, never from the display identity.  The token is never printed or logged.

Nothing here prints a password, hash, API key or session token.  The session stores only the public
account fields plus the opaque token.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import streamlit as st

from sowsprint.config import get_settings
from sowsprint.security import Authenticator
from sowsprint.workspace.auth_context import ServerAuthContext
from sowsprint.workspace.auth_session import default_session_store
from sowsprint.workspace.roles import WorkspacePermissionError

_SESSION_KEY = "workspace_identity"
_SESSION_TOKEN_KEY = "workspace_session_token"


@dataclass(frozen=True)
class WorkspaceIdentity:
    username: str
    display_name: str
    role: str

    @property
    def label(self) -> str:
        if self.display_name and self.display_name != self.username:
            return f"{self.display_name} ({self.username})"
        return self.username


@st.cache_resource(show_spinner=False)
def _auth_state() -> tuple[Authenticator | None, str]:
    """Return the process authenticator, or a user-facing reason it cannot be used."""
    settings = get_settings()
    if not settings.auth_enabled:
        return None, (
            "Authentication is disabled for this deployment. Review decisions need a signed-in "
            "identity, so approval and rejection remain blocked."
        )
    try:
        return Authenticator.from_settings(settings), ""
    except Exception as exc:
        return None, (
            "Authentication could not be configured for this deployment "
            f"({type(exc).__name__}); review decisions remain blocked."
        )


def current_principal():
    """Validate the session token against the trusted store and return its principal.

    Returns ``None`` (and clears the local identity) when the token is missing, expired, revoked
    or bound to changed roles.  Failing closed here means a stale session is asked to sign in again
    instead of showing controls the server would reject.
    """
    token = str(st.session_state.get(_SESSION_TOKEN_KEY) or "").strip()
    if not token:
        return None
    try:
        return default_session_store().validate(token, ServerAuthContext.from_settings())
    except WorkspacePermissionError:
        st.session_state.pop(_SESSION_KEY, None)
        st.session_state.pop(_SESSION_TOKEN_KEY, None)
        return None


def current_identity() -> WorkspaceIdentity | None:
    """The signed-in identity for this Streamlit session, or ``None``."""
    stored = st.session_state.get(_SESSION_KEY)
    if not stored:
        return None
    try:
        identity = WorkspaceIdentity(
            username=str(stored["username"]),
            display_name=str(stored.get("display_name") or stored["username"]),
            role=str(stored.get("role") or ""),
        )
    except (KeyError, TypeError):
        st.session_state.pop(_SESSION_KEY, None)
        st.session_state.pop(_SESSION_TOKEN_KEY, None)
        return None
    if not identity.username.strip():
        return None
    principal = current_principal()
    if principal is None:
        st.session_state.pop(_SESSION_KEY, None)
        st.session_state.pop(_SESSION_TOKEN_KEY, None)
        return None
    if principal.username != identity.username:
        # The session is authoritative; never show a different stored identity.
        st.session_state.pop(_SESSION_KEY, None)
        st.session_state.pop(_SESSION_TOKEN_KEY, None)
        return None
    return WorkspaceIdentity(
        username=principal.username,
        display_name=identity.display_name or principal.username,
        role=principal.roles,
    )


def current_session_token() -> str | None:
    """Return the opaque server-issued token for the current session state (never printed)."""
    token = str(st.session_state.get(_SESSION_TOKEN_KEY) or "").strip()
    return token or None


def sign_in(username: str, password: str) -> tuple[bool, str]:
    """Authenticate with the existing configuration.  Returns ``(ok, error_message)``."""
    authenticator, message = _auth_state()
    if authenticator is None:
        return False, message
    account = authenticator.authenticate_password(username.strip(), password)
    if account is None:
        # The authenticator deliberately does not say whether the username exists.
        return False, "Sign-in failed. Check the account credentials and try again."
    if not str(account.username or "").strip():  # pragma: no cover - defensive
        return False, "Sign-in did not return an account identifier."
    context = ServerAuthContext.from_settings()
    previous = current_session_token()
    if previous:
        default_session_store().revoke(previous)
    try:
        issued = default_session_store().issue(str(account.username), context)
    except WorkspacePermissionError:
        return False, (
            "Sign-in succeeded but no trusted Workspace session could be issued for this account. "
            "Ask the operator to configure the account in the server-side account store."
        )
    identity = WorkspaceIdentity(
        username=issued.principal.username,
        display_name=str(account.display_name or account.username),
        role=issued.principal.roles,
    )
    st.session_state[_SESSION_KEY] = asdict(identity)
    st.session_state[_SESSION_TOKEN_KEY] = issued.token
    return True, ""


def sign_out() -> None:
    token = current_session_token()
    if token:
        default_session_store().revoke(token)
    st.session_state.pop(_SESSION_KEY, None)
    st.session_state.pop(_SESSION_TOKEN_KEY, None)


def render_sign_in(*, key: str = "workspace_login", intro: str = "") -> None:
    """Render the Workspace sign-in form.  It never pre-fills a name."""
    _, message = _auth_state()
    if intro:
        st.info(intro)
    if message:
        st.error(message)
    with st.form(key):
        username = st.text_input("Username", key=f"{key}_username", autocomplete="username")
        password = st.text_input(
            "Password", type="password", key=f"{key}_password", autocomplete="current-password"
        )
        submitted = st.form_submit_button("Sign in")
    if submitted:
        ok, error = sign_in(username, password)
        if ok:
            st.rerun()
        else:
            st.error(error)


def render_identity_control(label: str = "Workspace account") -> WorkspaceIdentity | None:
    """Sidebar state: who is signed in, or that nobody is."""
    identity = current_identity()
    with st.sidebar:
        st.divider()
        st.caption(label)
        if identity is None:
            st.caption("Not signed in — approval and review actions are blocked.")
            return None
        st.markdown(f"**{identity.label}**")
        if identity.role:
            st.caption(f"Role: {identity.role}")
        if st.button("Sign out", key="workspace_sign_out"):
            sign_out()
            st.rerun()
    return identity
