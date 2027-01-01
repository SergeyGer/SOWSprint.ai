"""Signing-key management for Workspace session proofs (Issue #451).

Issue #449 factored the server-verifiable proof into :mod:`sowsprint.workspace.session_proof`, but
its signing key was either a process-random value or a single environment variable.  A restart or a
second process could not verify old proofs unless the same environment variable was configured, and
there was no supported way to rotate the key or retire an old one.

This module adds the production keyring used by :mod:`session_proof`:

* **Shared environment secret** (legacy/simple mode): ``SOWSPRINT_WORKSPACE_SESSION_SECRET`` for the
  active key and optional ``SOWSPRINT_WORKSPACE_SESSION_SECRET_PREVIOUS`` (comma/newline separated)
  for keys accepted during a rotation overlap.
* **Permission-restricted key file** (recommended shared/persistent mode):
  ``SOWSPRINT_WORKSPACE_SESSION_KEY_FILE`` points at a JSON keyring file.  The first key signs new
  proofs; retired keys in ``previous`` remain accepted until they are explicitly retired.  The file
  must be mode 0600 (no group/world bits) and is written atomically with that mode.
* **Development/test fallback**: when nothing is configured and the process is not in the
  ``production`` environment, :mod:`session_proof` keeps its historical process-random key.  In
  ``production`` a missing keyring fails closed: signing raises and verification returns false.

Secrets are never printed by this module.  Management helpers return fingerprints (a domain-separated
SHA-256 prefix), key counts and public metadata only.  The CLI wrapper is
``scripts/workspace_auth_admin.py``.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import stat
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from ..config import get_settings

#: Current shared HMAC secret (legacy/simple deployments and tests).
PROOF_SECRET_ENV = "SOWSPRINT_WORKSPACE_SESSION_SECRET"
#: Optional comma/newline separated retired secrets accepted during a rotation overlap.
PROOF_PREVIOUS_SECRETS_ENV = "SOWSPRINT_WORKSPACE_SESSION_SECRET_PREVIOUS"
#: Permission-restricted keyring file (recommended for production/multi-process deployments).
PROOF_KEY_FILE_ENV = "SOWSPRINT_WORKSPACE_SESSION_KEY_FILE"

KEY_FILE_VERSION = 1
KEY_BYTES = 32
#: Domain separation for environment-provided secrets (matches the Issue #449 derivation).
_ENV_SECRET_DOMAIN = "sowsprint-workspace-session-proof-v1:"


class AuthKeyConfigurationError(RuntimeError):
    """The shared signing key is missing, unreadable, malformed or permission-unsafe."""


@dataclass(frozen=True)
class AuthKeyRing:
    """The active signing key followed by retired keys accepted for verification."""

    active: bytes
    previous: tuple[bytes, ...] = ()
    source: str = ""

    @property
    def keys(self) -> tuple[bytes, ...]:
        return (self.active, *self.previous)

    @property
    def fingerprints(self) -> dict[str, object]:
        return {
            "active": key_fingerprint(self.active),
            "previous": [key_fingerprint(key) for key in self.previous],
            "source": self.source,
        }


def is_production_environment() -> bool:
    """Whether this process is configured as the production environment.

    ``Settings.environment`` is the authoritative source (``SOWSPRINT_ENVIRONMENT=production``).
    If settings cannot be loaded, fall back to reading the variable directly so a broken config
    cannot silently turn production fail-closed behaviour into a development fallback.
    """
    try:
        return get_settings().environment == "production"
    except Exception:
        return (os.environ.get("SOWSPRINT_ENVIRONMENT") or "").strip().lower() == "production"


def key_fingerprint(key: bytes) -> str:
    """A non-secret, stable identifier for a key; never reveals the key itself."""
    return hashlib.sha256(
        b"sowsprint-workspace-session-proof-fingerprint-v1:" + key
    ).hexdigest()[:16]


def _derive_env_key(secret: str) -> bytes:
    # Issue #456 (R-454-A): a raw non-UTF-8 byte sequence in the environment reaches Python as a
    # string containing surrogate escapes (``os.environ`` uses ``surrogateescape``).  Encoding it
    # raises ``UnicodeEncodeError``; treat that as a broken key configuration, never as a reason
    # to fall back to the process-random development key.  The error deliberately does not include
    # any part of the secret.
    try:
        material = (_ENV_SECRET_DOMAIN + secret).encode("utf-8")
    except UnicodeEncodeError as exc:
        raise AuthKeyConfigurationError(
            "the configured Workspace session proof secret contains invalid UTF-8 bytes"
        ) from exc
    return hashlib.sha256(material).digest()


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(text: object) -> bytes:
    raw = str(text or "").strip()
    if not raw:
        raise AuthKeyConfigurationError("the keyring contains an empty key entry")
    try:
        padding = "=" * (-len(raw) % 4)
        key = base64.urlsafe_b64decode((raw + padding).encode("ascii"))
    except Exception as exc:
        raise AuthKeyConfigurationError("the keyring contains malformed key material") from exc
    if len(key) != KEY_BYTES:
        raise AuthKeyConfigurationError(
            f"the keyring contains a key with {len(key)} bytes; {KEY_BYTES} are required"
        )
    return key


def _split_secrets(raw: str) -> list[str]:
    return [item.strip() for item in raw.replace("\r", "\n").replace(",", "\n").split("\n") if item.strip()]


def _ensure_private_file(path: Path) -> None:
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
    except OSError as exc:
        raise AuthKeyConfigurationError(f"the session proof key file {path} cannot be read") from exc
    if mode & 0o077:
        raise AuthKeyConfigurationError(
            f"the session proof key file {path} must not be accessible by group/others "
            f"(current mode {mode:04o}); run chmod 600 on it"
        )


def read_key_file(path: str | Path) -> AuthKeyRing:
    """Read and validate a mode-600 JSON keyring file."""
    target = Path(path)
    if not target.exists():
        raise AuthKeyConfigurationError(f"the session proof key file {target} does not exist")
    _ensure_private_file(target)
    try:
        raw = target.read_text(encoding="utf-8")
    except OSError as exc:
        raise AuthKeyConfigurationError(f"the session proof key file {target} cannot be read") from exc
    except UnicodeError as exc:
        # Issue #456 (R-454-A): malformed file bytes must produce the same structured error as
        # other malformed keyring inputs (and must not leak the bytes in the message).
        raise AuthKeyConfigurationError(
            f"the session proof key file {target} is not valid UTF-8"
        ) from exc
    try:
        payload = json.loads(raw)
    except ValueError as exc:
        raise AuthKeyConfigurationError(f"the session proof key file {target} is not valid JSON") from exc
    if not isinstance(payload, dict):
        raise AuthKeyConfigurationError(
            f"the session proof key file {target} has an unsupported version"
        )
    version = payload.get("version")
    # A malformed version (string/list/object/bool) is operator/DB-controlled input: fail with a
    # structured AuthKeyConfigurationError instead of leaking ValueError/TypeError.
    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version != KEY_FILE_VERSION
    ):
        raise AuthKeyConfigurationError(
            f"the session proof key file {target} has an unsupported version"
        )
    active = _b64decode(payload.get("active"))
    # Issue #456 (R-454-C): validate the type before any falsy fallback.  ``""``, ``0``, ``False``,
    # ``None`` and ``{}`` are wrong types, not "no previous keys"; only an absent field or a real
    # JSON list is acceptable.  The list itself may be empty (the normal keyring written by this
    # module).
    if "previous" in payload:
        previous_raw = payload["previous"]
        if not isinstance(previous_raw, list):
            raise AuthKeyConfigurationError(
                f"the session proof key file {target} has malformed previous keys"
            )
    else:
        previous_raw = []
    previous = tuple(_b64decode(item) for item in previous_raw)
    return AuthKeyRing(active=active, previous=previous, source="key-file")


def write_key_file(path: str | Path, active: bytes, previous: tuple[bytes, ...] | list[bytes] = ()) -> None:
    """Atomically write a permission-restricted (0600) keyring file."""
    target = Path(path)
    if len(active) != KEY_BYTES:
        raise AuthKeyConfigurationError(f"the active signing key must be {KEY_BYTES} bytes")
    for key in previous:
        if len(key) != KEY_BYTES:
            raise AuthKeyConfigurationError(f"every previous signing key must be {KEY_BYTES} bytes")
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": KEY_FILE_VERSION,
        "active": _b64encode(active),
        "previous": [_b64encode(key) for key in previous],
        "note": (
            "SOWSprint Workspace session proof keyring. Mode 600; never commit or share. "
            "Rotate with scripts/workspace_auth_admin.py rotate-key."
        ),
    }
    encoded = json.dumps(payload, indent=2) + "\n"
    temporary = target.with_name(f".{target.name}.{secrets.token_hex(6)}.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    finally:
        if temporary.exists():
            temporary.unlink()
    with suppress(OSError):  # pragma: no cover - filesystems without POSIX modes
        target.chmod(0o600)


def initialize_key_file(path: str | Path, *, replace: bool = False) -> AuthKeyRing:
    """Create a new keyring; refuse to overwrite an existing one unless ``replace=True``."""
    target = Path(path)
    if target.exists() and not replace:
        raise AuthKeyConfigurationError(
            f"the session proof key file {target} already exists; use rotate-key to change it"
        )
    ring = AuthKeyRing(active=secrets.token_bytes(KEY_BYTES), source="key-file")
    write_key_file(target, ring.active, ring.previous)
    return ring


def rotate_key_file(
    path: str | Path, *, keep_previous: int = 2, create_if_missing: bool = True
) -> tuple[AuthKeyRing, tuple[str, ...]]:
    """Rotate the active key, retaining old keys for verification overlap.

    Returns ``(new_ring, retired_fingerprints)``.  ``keep_previous`` bounds how many retired keys are
    retained after this rotation; the keys that fall off the end are returned as retired so an
    operator can record the intentional invalidation.  ``create_if_missing`` lets ``rotate-key``
    initialise an absent keyring.  The new active key is always generated server-side.
    """
    target = Path(path)
    if keep_previous < 0:
        raise ValueError("keep_previous must not be negative")
    existing: AuthKeyRing | None = None
    if target.exists():
        existing = read_key_file(target)
    elif not create_if_missing:
        raise AuthKeyConfigurationError(f"the session proof key file {target} does not exist")
    new_active = secrets.token_bytes(KEY_BYTES)
    candidates = ([] if existing is None else [existing.active, *existing.previous])
    kept = tuple(candidates[:keep_previous])
    retired = tuple(candidates[keep_previous:])
    ring = AuthKeyRing(active=new_active, previous=kept, source="key-file")
    write_key_file(target, ring.active, ring.previous)
    return ring, tuple(key_fingerprint(key) for key in retired)


def retire_previous_keys(path: str | Path) -> tuple[AuthKeyRing, tuple[str, ...]]:
    """Revoke every retired key, keeping only the active key for verification."""
    target = Path(path)
    existing = read_key_file(target)
    retained = AuthKeyRing(active=existing.active, source="key-file")
    write_key_file(target, retained.active, retained.previous)
    return retained, tuple(key_fingerprint(key) for key in existing.previous)


def load_keyring(*, key_file: str | Path | None = None) -> AuthKeyRing | None:
    """Resolve the configured keyring, or ``None`` when only the dev fallback is available.

    Precedence: permission-restricted key file, then shared environment secret (+ previous secrets).
    ``key_file`` lets diagnostics select a file explicitly; normal signing/verification uses the
    environment.  In production a missing keyring raises :class:`AuthKeyConfigurationError`.
    """
    key_file_text = str(key_file or os.environ.get(PROOF_KEY_FILE_ENV) or "").strip()
    if key_file_text:
        return read_key_file(key_file_text)
    # The remainder resolves the shared environment secret.
    secret = (os.environ.get(PROOF_SECRET_ENV) or "").strip()
    if secret:
        active = _derive_env_key(secret)
        previous_raw = os.environ.get(PROOF_PREVIOUS_SECRETS_ENV) or ""
        previous = tuple(
            _derive_env_key(item)
            for item in _split_secrets(previous_raw)
            if item and item != secret
        )
        return AuthKeyRing(active=active, previous=previous, source="environment")
    if is_production_environment():
        raise AuthKeyConfigurationError(
            "production requires a shared Workspace session proof key: set "
            f"{PROOF_KEY_FILE_ENV} (mode 600 keyring) or {PROOF_SECRET_ENV}. "
            "Refusing to use a process-random key."
        )
    return None


def keyring_status(*, key_file: str | Path | None = None) -> dict[str, object]:
    """Secret-free description of the configured keyring for diagnostics and the admin CLI."""
    production = is_production_environment()
    try:
        ring = load_keyring(key_file=key_file)
    except (AuthKeyConfigurationError, ValueError, TypeError) as exc:
        return {
            "production": production,
            "configured": False,
            "valid": False,
            "error": str(exc),
            "active_fingerprint": "",
            "previous_fingerprints": [],
            "previous_count": 0,
            "source": "",
            "process_random_fallback": False,
        }
    if ring is None:
        return {
            "production": production,
            "configured": False,
            "valid": True,
            "error": "",
            "active_fingerprint": "",
            "previous_fingerprints": [],
            "previous_count": 0,
            "source": "process-random-development",
            "process_random_fallback": True,
        }
    return {
        "production": production,
        "configured": True,
        "valid": True,
        "error": "",
        "active_fingerprint": key_fingerprint(ring.active),
        "previous_fingerprints": [key_fingerprint(key) for key in ring.previous],
        "previous_count": len(ring.previous),
        "source": ring.source,
        "process_random_fallback": False,
    }


__all__ = [
    "KEY_BYTES",
    "KEY_FILE_VERSION",
    "PROOF_KEY_FILE_ENV",
    "PROOF_PREVIOUS_SECRETS_ENV",
    "PROOF_SECRET_ENV",
    "AuthKeyConfigurationError",
    "AuthKeyRing",
    "initialize_key_file",
    "is_production_environment",
    "key_fingerprint",
    "keyring_status",
    "load_keyring",
    "read_key_file",
    "retire_previous_keys",
    "rotate_key_file",
    "write_key_file",
]
