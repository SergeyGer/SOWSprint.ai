"""Pre-flight guard for controlled experiments (AI-REPAIR-01 Phase 4, P0).

An experimental live run may only execute with confirmed dry-run integrations. The mode is read from the effective
Settings object the run will use, never from an intended command line flag alone.
"""

from __future__ import annotations

from typing import Any


class IntegrationModeError(PermissionError):
    """Raised when an experiment is requested without confirmed dry-run integrations."""


def require_dry_run(settings: Any, *, experiment: bool) -> str:
    """Return the confirmed mode for an experiment or raise; non-experimental runs are returned unchanged."""
    mode = str(getattr(settings, "publication_mode", "unknown"))
    if not experiment:
        return mode
    if not bool(getattr(settings, "dry_run_integrations", False)):
        raise IntegrationModeError(
            "experiment blocked: dry_run_integrations is false in the effective settings "
            f"(publication_mode={mode}); confirm dry-run integrations before launching"
        )
    return mode
