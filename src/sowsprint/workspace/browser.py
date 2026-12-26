"""Small Playwright launcher shared by the Phase 5.15C browser tests and screenshot script.

The host may have a Playwright package whose bundled browser revision is not the one cached on disk (this
is what happened in the development container: Playwright 1.63 expected revision 1243, while the cache
held 1255).  The helper first tries Playwright's normal launch, then any cached Chromium executable, so the
browser evidence is produced instead of silently skipped.  If neither works the caller decides whether to
skip (NOT RUN) or fail.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any


def chromium_candidates() -> list[Path]:
    """Cached Chromium/headless-shell executables, newest revision first."""
    roots: list[Path] = []
    if os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
        roots.append(Path(os.environ["PLAYWRIGHT_BROWSERS_PATH"]))
    roots.append(Path.home() / ".cache" / "ms-playwright")
    candidates: list[Path] = []
    for root in roots:
        if not root.is_dir():
            continue
        for directory in sorted(root.glob("chromium_headless_shell-*"), reverse=True):
            candidates.append(
                directory / "chrome-headless-shell-linux64" / "chrome-headless-shell"
            )
        for directory in sorted(root.glob("chromium-*"), reverse=True):
            candidates.append(directory / "chrome-linux64" / "chrome")
            candidates.append(directory / "chrome-linux" / "chrome")
    explicit = os.environ.get("SOWSPRINT_CHROMIUM_EXECUTABLE")
    if explicit:
        candidates.insert(0, Path(explicit))
    seen: set[Path] = set()
    result: list[Path] = []
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        if candidate.is_file() and os.access(candidate, os.X_OK):
            result.append(candidate)
    return result


def launch_chromium(playwright: Any, *, headless: bool = True) -> Any:
    """Launch Chromium, falling back to a cached executable when Playwright's own is absent."""
    errors: list[str] = []
    try:
        return playwright.chromium.launch(headless=headless, args=["--no-sandbox"])
    except Exception as exc:
        errors.append(f"default launch: {type(exc).__name__}")
    for candidate in chromium_candidates():
        try:
            return playwright.chromium.launch(
                headless=headless,
                executable_path=str(candidate),
                args=["--no-sandbox"],
            )
        except Exception as exc:
            errors.append(f"{candidate.name}: {type(exc).__name__}")
    raise RuntimeError(
        "no usable Chromium executable found (" + "; ".join(errors) + "); install one with "
        "`python -m playwright install chromium` or set SOWSPRINT_CHROMIUM_EXECUTABLE"
    )
