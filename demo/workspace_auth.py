"""Signed-in identity for the Workspace screens (Phase 5.15C).

The existing ``SOWSPRINT_AUTH_*`` configuration and :class:`sowsprint.security.Authenticator` are reused.
The Workspace never assumes a name: an approval/rejection uses the identifier of the authenticated
session, and a deployment with authentication disabled (or an anonymous session) has no identity, so the
application-level gate refuses the decision.  A hard-coded reviewer fallback is never used.

Nothing here prints a password, hash or API key.  The session stores only the public account fields.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import streamlit as st

from sowsprint.config import get_settings
from sowsprint.security import Authenticator

_SESSION_KEY = "workspace_identity"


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
        return None
    return identity if identity.username.strip() else None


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
    identity = WorkspaceIdentity(
        username=str(account.username),
        display_name=str(account.display_name or account.username),
        role=str(account.role or ""),
    )
    st.session_state[_SESSION_KEY] = asdict(identity)
    return True, ""


def sign_out() -> None:
    st.session_state.pop(_SESSION_KEY, None)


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
