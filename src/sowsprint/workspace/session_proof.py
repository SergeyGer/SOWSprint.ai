"""Server-verifiable session proof for Workspace ledger rows (Issue #449 remediation, #451).

Issue #449 originally recorded only ``auth_method="session"`` and the public ``session_id`` in the
decision and provisioning ledgers.  Those are ordinary database columns: a direct SQLite writer could
fabricate both and satisfy the publication gate (finding F-4 of the independent verification).

This module adds a server-verifiable proof bound to the action that was authorised:

* an HMAC-SHA256 over a canonical JSON payload containing the schema version, action, run id,
  revision number, snapshot digest, actor, trusted role string, public session id, auth source,
  session issue/expiry timestamps and (for provisioning) destinations;
* the signing key is server-side and never stored in a ledger.  Issue #451 adds a persistent,
  permission-restricted keyring (see :mod:`sowsprint.workspace.auth_keys`), environment-secret
  rotation and a production requirement for a shared key.  In development/test with no key
  configured, a random 256-bit key is generated once per process (the historical fallback);
* the proof value stored in the ledger is ``sp1.<base64url(payload)>.<hmac-hex>``.  It contains no
  bearer token and no secret; it is safe to show in a diagnostic (the ledger rows themselves are
  server-side data).

Verification accepts the active key and any retired key still present in the keyring (a bounded
rotation overlap).  Retiring a key and rotating the active key are explicit operator actions through
:mod:`sowsprint.workspace.auth_keys` / ``scripts/workspace_auth_admin.py``.  A deployment in the
``production`` environment with neither the key file nor the shared secret fails closed: signing
raises and verification returns false.

Publication and any live provisioning boundary re-compute the HMAC and compare the signed fields with
the ledger row, the requested run/revision/digest and the action being authorised.  A fabricated
``auth_method``/``session_id`` pair, a copied proof from another run/revision/action/actor/session,
and an expired proof are all rejected.  Old rows that predate the proof column have no proof and fail
closed for real publication (synthetic/``explicit_test`` rows do not rely on this proof).

Residual limitation: in-process code can read the signing key, and a database writer who also knows
the key can forge rows.  Protect the process, the key file/secret and the stores.  See
``docs/fin-509/phase5.20a-issue451-progress.md``.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

from .auth_keys import (
    PROOF_KEY_FILE_ENV,
    PROOF_PREVIOUS_SECRETS_ENV,
    PROOF_SECRET_ENV,
    AuthKeyConfigurationError,
    keyring_status,
    load_keyring,
)

PROOF_PREFIX = "sp1"
PROOF_VERSION = 1

_PROCESS_KEY = secrets.token_bytes(32)


def _candidate_keys() -> tuple[bytes, ...]:
    """Verification keys in order: active first, then retired keys; dev fallback last."""
    ring = load_keyring()
    if ring is not None:
        return ring.keys
    return (_PROCESS_KEY,)


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode((text + padding).encode("ascii"))


def _canonical(payload: dict[str, object]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )


def _mac(payload_bytes: bytes, key: bytes) -> str:
    return hmac.new(key, payload_bytes, hashlib.sha256).hexdigest()


def _clean(value: object) -> str:
    return str(value or "").strip()


def sign_session_proof(
    *,
    action: str,
    run_id: str,
    snapshot_digest: str,
    actor_id: str,
    actor_role: str,
    session_id: str,
    auth_source: str = "",
    issued_at: float,
    expires_at: float,
    revision_number: int | None = None,
    destinations: tuple[str, ...] | list[str] = (),
) -> str:
    """Sign the exact authority a Workspace write is about to record.

    ``action`` is ``approve``, ``reject`` or ``confirm_provisioning``.  The returned proof is bound
    to the run/revision/digest/actor/role/session/expiry and can only be produced by a server-side
    holder of the signing key.  In production a missing shared key raises
    :class:`AuthKeyConfigurationError` instead of falling back to a process-local key.
    """
    action_text = _clean(action)
    run_text = _clean(run_id)
    digest_text = _clean(snapshot_digest)
    actor_text = _clean(actor_id)
    role_text = _clean(actor_role)
    session_text = _clean(session_id)
    if not all((action_text, run_text, digest_text, actor_text, role_text, session_text)):
        raise ValueError("a session proof needs an action, run, digest, actor, role and session id")
    if not session_text:
        raise ValueError("a session proof needs a session id")
    active_key = _candidate_keys()[0]
    destinations_list = [str(item) for item in destinations if str(item).strip()]
    payload: dict[str, object] = {
        "v": PROOF_VERSION,
        "action": action_text,
        "run_id": run_text,
        "revision_number": None if revision_number is None else int(revision_number),
        "snapshot_digest": digest_text,
        "actor_id": actor_text,
        "actor_role": role_text,
        "session_id": session_text,
        "auth_source": _clean(auth_source),
        "issued_at": round(float(issued_at), 6),
        "expires_at": round(float(expires_at), 6),
        "destinations": destinations_list,
    }
    encoded = _b64encode(_canonical(payload))
    mac = _mac(encoded.encode("ascii"), active_key)
    return f"{PROOF_PREFIX}.{encoded}.{mac}"


def _decode_payload(encoded: str) -> dict[str, object] | None:
    try:
        payload = json.loads(_b64decode(encoded).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(payload, dict) or int(payload.get("v") or 0) != PROOF_VERSION:
        return None
    return payload


def decode_session_proof(proof: str) -> dict[str, object] | None:
    """Verify the MAC with an accepted key and return the signed payload, or ``None``."""
    candidate = _clean(proof)
    if not candidate:
        return None
    parts = candidate.split(".")
    if len(parts) != 3 or parts[0] != PROOF_PREFIX:
        return None
    encoded = parts[1]
    try:
        keys = _candidate_keys()
    except AuthKeyConfigurationError:
        # Missing/unreadable required production key: verification fails closed.
        return None
    payload_bytes = encoded.encode("ascii")
    for key in keys:
        if hmac.compare_digest(parts[2], _mac(payload_bytes, key)):
            return _decode_payload(encoded)
    return None


def verify_session_proof(
    proof: str,
    *,
    action: str,
    run_id: str,
    snapshot_digest: str,
    actor_id: str,
    actor_role: str,
    session_id: str,
    auth_source: str = "",
    revision_number: int | None = None,
    destinations: tuple[str, ...] | list[str] = (),
    now: float | None = None,
    require_unexpired: bool = True,
) -> bool:
    """Check that ``proof`` is a genuine, unexpired proof for exactly this authority.

    The signed expiry is the session expiry at the time the write was authorised.  Once it has
    passed, the proof is no longer accepted: the operator must sign in again and re-record the
    decision/confirmation.  ``require_unexpired=False`` is only for forensic/diagnostic readers and
    is never used by publication or provisioning.
    """
    payload = decode_session_proof(proof)
    if payload is None:
        return False
    if _clean(payload.get("action")) != _clean(action):
        return False
    if _clean(payload.get("run_id")) != _clean(run_id):
        return False
    if _clean(payload.get("snapshot_digest")) != _clean(snapshot_digest):
        return False
    if _clean(payload.get("actor_id")) != _clean(actor_id):
        return False
    if _clean(payload.get("actor_role")) != _clean(actor_role):
        return False
    if _clean(payload.get("session_id")) != _clean(session_id):
        return False
    if _clean(payload.get("auth_source")) != _clean(auth_source):
        return False
    signed_revision = payload.get("revision_number")
    if (None if signed_revision is None else int(signed_revision)) != (
        None if revision_number is None else int(revision_number)
    ):
        return False
    signed_destinations = payload.get("destinations") or []
    expected_destinations = [str(item) for item in destinations if str(item).strip()]
    if sorted(str(item) for item in signed_destinations) != sorted(expected_destinations):
        return False
    expires_raw = payload.get("expires_at")
    issued_raw = payload.get("issued_at")
    try:
        expires_at = float(expires_raw)  # type: ignore[arg-type]
        issued_at = float(issued_raw)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return False
    if expires_at <= issued_at:
        return False
    return not (require_unexpired and (time.time() if now is None else now) >= expires_at)


def session_proof_key_status() -> dict[str, object]:
    """Secret-free keyring status (alias of :func:`auth_keys.keyring_status`)."""
    return keyring_status()


__all__ = [
    "PROOF_KEY_FILE_ENV",
    "PROOF_PREFIX",
    "PROOF_PREVIOUS_SECRETS_ENV",
    "PROOF_SECRET_ENV",
    "PROOF_VERSION",
    "AuthKeyConfigurationError",
    "decode_session_proof",
    "session_proof_key_status",
    "sign_session_proof",
    "verify_session_proof",
]
