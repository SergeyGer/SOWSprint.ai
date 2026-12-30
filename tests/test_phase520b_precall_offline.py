"""Offline regression for the Phase 5.20B pre-call reconstruction.

The first paid attempt stopped before any provider call because the pre-call
rebuild raised ``NameError: CritiqueReport``.  The import is fixed; this test
runs the same no-network reconstruction in a subprocess (outside the pytest
write guard, because the runner reads its own frozen Scenario B store) for all
three frozen sessions and checks the canonical authorised request SHA.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = "1d455c9ea375cb29e8760bcbe48ae8a16cfe51466f2d4252e7bec949cbd7870e"


def test_precall_reconstruction_is_importable_and_matches_frozen_request() -> None:
    script = ROOT / "scripts" / "phase520b_precall_check.py"
    completed = subprocess.run(
        [sys.executable, str(script)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert completed.returncode == 0, completed.stderr[-2000:]
    result = json.loads(completed.stdout)
    assert result["all_match"] is True
    assert result["expected_request_sha256"] == EXPECTED
    for ordinal in ("1", "2", "3"):
        assert result["sessions"][ordinal]["request_sha256"] == EXPECTED
    assert result["paid_calls"] == 0 and result["network_calls"] == 0
