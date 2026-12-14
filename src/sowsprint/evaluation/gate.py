"""The acceptance gate: no reproducible development evidence, no acceptance run.

An acceptance run started on a development figure that cannot be reproduced is not evidence, it is a
provenance gap. This gate refuses in that case and reports why.
"""

from __future__ import annotations

import pathlib

from .manifest import ExecutionManifest, load_manifest, write_manifest


class AcceptanceRefusedError(RuntimeError):
    """Raised when the preconditions for an acceptance run are not met."""


def _find_gate(directory: pathlib.Path) -> pathlib.Path | None:
    for name in ("dev-gate.json", "dev-gate-manifest.json"):
        candidate = directory / name
        if candidate.is_file():
            return candidate
    return None


def check_preconditions(*, acceptance_dir: pathlib.Path, manifest: ExecutionManifest) -> dict:
    """Return the gate record, or raise with every reason the run must not start."""
    gate_path = _find_gate(acceptance_dir)
    if gate_path is None:
        raise AcceptanceRefusedError("no development-gate record: an acceptance run needs a reproducible development result")

    gate = load_manifest(gate_path)
    problems: list[str] = []
    if not gate.get("reproducible"):
        problems.append("the development-gate record is not reproducible (dirty tree or missing commit)")
    if gate.get("commit") != manifest.commit:
        problems.append(
            f"development evidence was produced on {str(gate.get('commit', '?'))[:12]}, "
            f"this tree is {manifest.commit[:12] or '?'}"
        )
    for name, checksum in (gate.get("dataset_checksums") or {}).items():
        current = manifest.dataset_checksums.get(name)
        if current is None:
            problems.append(f"dataset file missing since the development run: {name}")
        elif current != checksum:
            problems.append(f"dataset file changed since the development run: {name}")

    if problems:
        raise AcceptanceRefusedError("; ".join(problems))
    return gate


def record_gate(manifest: ExecutionManifest, path: pathlib.Path) -> None:
    """Write the development-gate record an acceptance run will later require."""
    write_manifest(manifest, path)
