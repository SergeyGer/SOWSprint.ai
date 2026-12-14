"""Evaluation execution manifest.

A development macro-F1 of 0.925 was published that could not be reproduced from the committed tree, and an
acceptance run was started on the strength of it. This module makes that failure visible in advance: an
evaluation records exactly what it evaluated.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import platform
import subprocess
import sys
from dataclasses import asdict, dataclass, field


def _sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return ""


@dataclass
class ExecutionManifest:
    """Everything needed to say what was evaluated, without trusting the person who ran it."""

    commit: str
    dirty: bool
    dataset_checksums: dict[str, str] = field(default_factory=dict)
    script_hashes: dict[str, str] = field(default_factory=dict)
    model_identifier: str = ""
    python_version: str = ""
    platform: str = ""
    configuration: dict[str, str] = field(default_factory=dict)
    exit_status: int = 0
    timestamp: str = ""

    @property
    def reproducible(self) -> bool:
        """A clean tree with a commit and dataset checksums can be reproduced; anything else cannot."""
        return bool(self.commit) and not self.dirty and bool(self.dataset_checksums)

    def to_dict(self) -> dict:
        return asdict(self) | {"reproducible": self.reproducible}


def build_manifest(*, dataset_dir: pathlib.Path, scripts: list[pathlib.Path],
                   model_identifier: str = "", configuration: dict[str, str] | None = None,
                   timestamp: str = "") -> ExecutionManifest:
    checksums = {
        path.name: _sha256(path)
        for path in sorted(dataset_dir.glob("*"))
        if path.is_file() and path.suffix in {".jsonl", ".json", ".md"}
    }
    script_hashes = {path.name: _sha256(path) for path in scripts if path.is_file()}
    # Evaluation outputs are the artefacts this manifest describes; they must not make the tree look dirty,
    # or a record of a clean evaluation could never be written without invalidating itself.
    ignored = {"data/acceptance/dev-gate.json", "data/acceptance/last-run.json",
               "data/acceptance/reviewer-assistance.json", "data/acceptance/experiment-assessors.json",
               "data/acceptance/experiment-decomposition.json", "data/acceptance/experiment-sufficiency.json"}
    changed = [line for line in _git("status", "--porcelain").splitlines()
               if line[3:].strip() not in ignored]
    return ExecutionManifest(
        commit=_git("rev-parse", "HEAD"),
        dirty=bool(changed),
        dataset_checksums=checksums,
        script_hashes=script_hashes,
        model_identifier=model_identifier,
        python_version=sys.version.split()[0],
        platform=platform.platform(),
        configuration=configuration or {},
        timestamp=timestamp,
    )


def write_manifest(manifest: ExecutionManifest, path: pathlib.Path) -> None:
    path.write_text(json.dumps(manifest.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def load_manifest(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
