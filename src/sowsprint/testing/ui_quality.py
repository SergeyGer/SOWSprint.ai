"""Automated UI quality: the checks a person looking at a screen cannot do repeatably.

Why this is static rather than a browser suite
----------------------------------------------
The specification asks for browser suites with screenshots and traces. That is the right end state
and it is **not** what this file is: driving a browser needs a browser, a served application and a
network, and none of those exist in the job that runs on every push.

What does exist is the interface's own rendering, as strings. Contrast ratios, escaping, labels and
hardcoded colours are all decidable from those strings — they are exactly the properties that go
wrong when nobody is looking, and they are cheap enough to check on every commit.

The browser suite remains open. Pretending a static analyser is one would be the worse outcome.

What is checked
---------------
* **Contrast** — WCAG ratios for every text colour against every surface, computed from the palette
  rather than sampled from a screenshot.
* **Escaping** — user text rendered through a component must not produce live markup.
* **Labels** — an interactive element with no accessible text is unusable to anybody not looking at
  it.
* **Hardcoded colours** — a hex outside the palette drifts from it the first time the palette moves.
* **Determinism** — the same input renders the same string, or no test of rendering means anything.

A deliberately broken interface must fail this. That is the acceptance criterion, and it is tested
by breaking one on purpose.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class QualityFinding:
    """One problem, with what it was measured on."""

    check: str
    severity: Severity
    subject: str
    detail: str
    measured: float | None = None
    required: float | None = None

    def describe(self) -> str:
        value = ""
        if self.measured is not None:
            value = f" ({self.measured:.2f}, needs {self.required:.2f})" if self.required else f" ({self.measured:.2f})"
        return f"[{self.severity.value}] {self.check}: {self.subject}{value} — {self.detail}"


@dataclass
class QualityReport:
    findings: list[QualityFinding] = field(default_factory=list)
    checked: dict[str, int] = field(default_factory=dict)

    @property
    def errors(self) -> list[QualityFinding]:
        return [f for f in self.findings if f.severity is Severity.ERROR]

    @property
    def passed(self) -> bool:
        return not self.errors

    def as_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "checked": self.checked,
            "errors": len(self.errors),
            "warnings": len(self.findings) - len(self.errors),
            "findings": [
                {
                    "check": finding.check,
                    "severity": finding.severity.value,
                    "subject": finding.subject,
                    "detail": finding.detail,
                    "measured": finding.measured,
                    "required": finding.required,
                }
                for finding in self.findings
            ],
        }

    def render(self) -> str:
        if not self.findings:
            counts = ", ".join(f"{value} {name}" for name, value in sorted(self.checked.items()))
            return f"UI quality: passed ({counts})"
        lines = [f"UI quality: {'passed' if self.passed else 'FAILED'}"]
        lines += [f"  {finding.describe()}" for finding in self.findings]
        return "\n".join(lines)


# ---------------------------------------------------------------------------------------------
# Contrast
# ---------------------------------------------------------------------------------------------

#: WCAG 2.1 AA: 4.5:1 for normal text, 3:1 for large text and UI components.
AA_TEXT = 4.5
AA_LARGE = 3.0


def _linear(channel: int) -> float:
    value = max(0, min(255, channel)) / 255.0
    return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4


def parse_rgba(value: str) -> tuple[int, int, int, float] | None:
    """Parse a hex or rgb()/rgba() colour into sRGB bytes and an alpha, or None.

    None rather than a guess: a colour this cannot read is a colour whose contrast cannot be judged,
    and silently treating it as black would make every check pass.
    """
    text = (value or "").strip().lower()
    match = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", text)
    if match:
        digits = match.group(1)
        if len(digits) == 3:
            digits = "".join(char * 2 for char in digits)
        return int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16), 1.0
    match = re.fullmatch(
        r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+)\s*)?\)", text
    )
    if match:
        alpha = float(match.group(4)) if match.group(4) is not None else 1.0
        return int(match.group(1)), int(match.group(2)), int(match.group(3)), alpha
    return None


def composite(foreground: str, background: tuple[int, int, int]) -> tuple[int, int, int] | None:
    """Blend a possibly-transparent colour over an opaque one, in sRGB space.

    Compositing in sRGB and *then* linearising for luminance is the correct order. Doing it the other
    way round turned a 10%-opacity surface into a solid mid-grey and reported every text colour as
    failing against it — a false alarm that would have taught everybody to ignore the check.
    """
    parsed = parse_rgba(foreground)
    if parsed is None:
        return None
    red, green, blue, alpha = parsed
    if alpha >= 1.0:
        return red, green, blue
    return (
        round(red * alpha + background[0] * (1 - alpha)),
        round(green * alpha + background[1] * (1 - alpha)),
        round(blue * alpha + background[2] * (1 - alpha)),
    )


def relative_luminance(colour: tuple[int, int, int]) -> float:
    red, green, blue = (_linear(channel) for channel in colour)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(foreground: str, background: str | tuple[int, int, int]) -> float | None:
    """WCAG contrast ratio, or None when either colour cannot be parsed."""
    if isinstance(background, str):
        parsed_background = parse_rgba(background)
        if parsed_background is None:
            return None
        if parsed_background[3] < 1.0:
            # A translucent background is composited over the page before anything is measured
            # against it. Taking its channels at face value made a 10% surface as dark as the
            # colour it is made of.
            blended_background = composite(background, _PAGE)
            if blended_background is None:  # pragma: no cover - parse already succeeded
                return None
            background = blended_background
        else:
            background = (parsed_background[0], parsed_background[1], parsed_background[2])
    foreground_rgb = composite(foreground if isinstance(foreground, str) else "#000000", background)
    if foreground_rgb is None:
        return None
    lighter, darker = sorted(
        (relative_luminance(foreground_rgb), relative_luminance(background)), reverse=True
    )
    return (lighter + 0.05) / (darker + 0.05)


#: The page the semi-transparent surfaces sit on.
_PAGE = (11, 18, 32)

#: Surfaces a text colour can land on. Semi-transparent ones are composited over the page.
_SURFACES = ("surface", "surface_strong")
_TEXT_ROLES = ("text", "text_muted", "text_strong", "accent", "success", "warning", "danger", "neutral")


def check_palette(design) -> QualityReport:
    """Every text role against every surface it can appear on."""
    report = QualityReport()
    palette = design.palette

    backgrounds: list[tuple[str, tuple[int, int, int]]] = [("page", _PAGE)]
    for name in _SURFACES:
        value = getattr(palette, name, "")
        blended = composite(value, _PAGE)
        if blended is None:
            report.findings.append(
                QualityFinding(
                    check="contrast",
                    severity=Severity.ERROR,
                    subject=name,
                    detail="surface colour could not be parsed",
                )
            )
            continue
        backgrounds.append((name, blended))

    checked = 0
    for role in _TEXT_ROLES:
        foreground = getattr(palette, role, "")
        for name, background in backgrounds:
            checked += 1
            ratio = contrast_ratio(foreground, background)
            if ratio is None:
                report.findings.append(
                    QualityFinding(
                        check="contrast",
                        severity=Severity.ERROR,
                        subject=f"{role} on {name}",
                        detail="colour could not be parsed, so contrast cannot be judged",
                    )
                )
                continue
            if ratio < AA_TEXT:
                report.findings.append(
                    QualityFinding(
                        check="contrast",
                        severity=Severity.ERROR,
                        subject=f"{role} on {name}",
                        detail="below WCAG AA for normal text",
                        measured=ratio,
                        required=AA_TEXT,
                    )
                )
    report.checked["contrast"] = checked
    return report


# ---------------------------------------------------------------------------------------------
# Rendered output
# ---------------------------------------------------------------------------------------------

_TAG = re.compile(r"<([a-zA-Z][a-zA-Z0-9]*)\b([^>]*)>")
_ATTR = re.compile(r'([a-zA-Z-]+)="([^"]*)"')
_HEX = re.compile(r"#[0-9a-fA-F]{6}\b")
_INTERACTIVE = {"a", "button", "input", "select", "textarea"}


def check_rendered(html: str, *, user_text: str = "", design=None) -> QualityReport:
    """Checks that need the rendered string rather than the palette.

    ``user_text`` is a deliberately hostile string the caller has already run through the component
    under test; if it appears as live markup, the component does not escape.
    """
    report = QualityReport()
    checked = 0

    if user_text:
        checked += 1
        if user_text in html:
            report.findings.append(
                QualityFinding(
                    check="escaping",
                    severity=Severity.ERROR,
                    subject=user_text[:40],
                    detail="user text appears verbatim in the output and will render as markup",
                )
            )

    palette_hexes = set()
    if design is not None:
        for role in (*_TEXT_ROLES, *_SURFACES, "border", "neutral"):
            value = getattr(design.palette, role, "")
            if value.startswith("#"):
                palette_hexes.add(value.lower())

    for match in _TAG.finditer(html):
        tag = match.group(1).lower()
        attributes = dict(_ATTR.findall(match.group(2) or ""))
        checked += 1
        if tag in _INTERACTIVE:
            has_label = any(key in attributes for key in ("aria-label", "title", "alt"))
            text_after = html[match.end() : match.end() + 120]
            has_text = bool(re.sub(r"<[^>]+>", "", text_after).strip())
            if not has_label and not has_text:
                report.findings.append(
                    QualityFinding(
                        check="labels",
                        severity=Severity.ERROR,
                        subject=f"<{tag}>",
                        detail="interactive element has no accessible label",
                    )
                )
        for value in attributes.values():
            for colour in _HEX.findall(value):
                checked += 1
                if design is not None and colour.lower() not in palette_hexes:
                    report.findings.append(
                        QualityFinding(
                            check="hardcoded-colour",
                            severity=Severity.ERROR,
                            subject=f"<{tag}> {colour}",
                            detail="colour is not in the palette and will not follow a palette change",
                        )
                    )

    report.checked["rendered"] = checked
    return report


def check_determinism(render: Any, *args: Any, **kwargs: Any) -> QualityReport:
    """Render twice and compare. If these differ, no other rendering test means anything."""
    report = QualityReport()
    first = render(*args, **kwargs)
    second = render(*args, **kwargs)
    report.checked["determinism"] = 1
    if first != second:
        report.findings.append(
            QualityFinding(
                check="determinism",
                severity=Severity.ERROR,
                subject=getattr(render, "__name__", "render"),
                detail="the same input produced different output",
            )
        )
    return report


def merge(*reports: QualityReport) -> QualityReport:
    combined = QualityReport()
    for report in reports:
        combined.findings.extend(report.findings)
        for name, count in report.checked.items():
            combined.checked[name] = combined.checked.get(name, 0) + count
    return combined


def suite(design=None) -> QualityReport:
    """Every check that can run without a browser, over the shipped components."""
    from sowsprint.ui.design import (
        DEFAULT,
        card,
        chip,
        empty_state,
        progress,
        section,
        status_chip,
        tile,
    )
    from sowsprint.ui.documents import DocumentSummary, render_document_index
    from sowsprint.ui.inspection import render_decision_panel, render_pending_state
    from sowsprint.ui.stages import progress_for, render_progress
    from sowsprint.ui.wizard import (
        WizardState,
        render_journey_choice,
        render_sources_review,
    )

    resolved = design or DEFAULT
    hostile = '<script>alert("x")</script>'

    reports = [
        check_palette(resolved),
        check_rendered(card("", title=hostile), user_text=hostile, design=resolved),
        check_rendered(chip(hostile), user_text=hostile, design=resolved),
        check_rendered(status_chip(hostile), user_text=hostile, design=resolved),
        check_rendered(tile(hostile, hostile), user_text="<script>", design=resolved),
        check_rendered(section(hostile, "", hint=hostile), user_text=hostile, design=resolved),
        check_rendered(empty_state(hostile), user_text=hostile, design=resolved),
        check_rendered(progress(42), design=resolved),
        check_rendered(render_document_index([DocumentSummary("r1", hostile, status="failed")]), design=resolved),
        check_rendered(render_document_index([]), design=resolved),
        check_rendered(render_journey_choice(design=resolved), design=resolved),
        check_rendered(render_sources_review(WizardState(jurisdiction="EU"), design=resolved), design=resolved),
        check_rendered(render_progress(progress_for("critic"), design=resolved), design=resolved),
        check_rendered(render_pending_state(error="x", design=resolved), design=resolved),
        check_rendered(render_decision_panel(available=False, reason="blocked", design=resolved), design=resolved),
        check_determinism(render_journey_choice, design=resolved),
        check_determinism(render_document_index, [DocumentSummary("r1", "T")], design=resolved),
    ]
    return merge(*reports)
