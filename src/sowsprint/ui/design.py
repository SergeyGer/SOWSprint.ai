"""The design system: tokens and components, in one place.

Why this exists
---------------
Before this module, every colour, radius and font size in the interface was written inline at the
point of use — `#94a3b8`, `rgba(148,163,184,0.10)`, `border-radius:8px` repeated in a dozen
f-strings. That has three consequences, and only the first is cosmetic:

* the same idea looks slightly different in different places, because nothing enforces agreement;
* a status colour means whatever the last author meant by it — "amber" for a warning and amber for a
  brand accent are indistinguishable to a reader;
* changing anything means finding every occurrence, and the ones you miss are invisible until
  somebody screenshots the page.

Tokens make the third consequence a one-line change. Components make the first two impossible to
express by accident, because there is no way to write a card that is not a card.

Two rules this module follows
-----------------------------
**Escape everything that came from a user.** Every component that takes text runs it through
``escape()``. Chainlit renders message content as raw HTML, so a document title is an injection
point, and the place to close it is here rather than at each call site.

**Render deterministically.** No timestamps, no random ids, no environment reads. The same input
produces the same string, which is what makes the components testable without a browser.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from html import escape as _html_escape


def escape(value: object) -> str:
    """Escape text for inclusion in HTML.

    ``quote=True`` is the default, which matters: an attribute value built from a document title is
    an injection point just as much as body text is.
    """
    return _html_escape("" if value is None else str(value), quote=True)


# ---------------------------------------------------------------------------------------------
# Tokens
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Palette:
    """Colours by role, not by appearance.

    ``amber`` is not a colour here; ``warning`` is. A component asks for the role and gets whatever
    the palette says that role looks like, so "make warnings more muted" is one edit rather than a
    search for a hex code.
    """

    surface: str = "rgba(148,163,184,0.10)"
    surface_strong: str = "rgba(148,163,184,0.18)"
    border: str = "rgba(148,163,184,0.28)"
    text: str = "#e2e8f0"
    text_muted: str = "#94a3b8"
    text_strong: str = "#f8fafc"
    # Measured, not chosen by eye. Every one of these clears WCAG AA (4.5:1) against the page and
    # against both surfaces, which the first version did not: accent measured 4.43, danger 4.33 and
    # neutral 2.94 against the strong surface. Those figures are checked by
    # `sowsprint.testing.ui_quality` on every push, so the palette cannot drift back below the bar.
    accent: str = "#60a5fa"
    success: str = "#10b981"
    warning: str = "#f59e0b"
    danger: str = "#f87171"
    neutral: str = "#94a3b8"


@dataclass(frozen=True)
class Spacing:
    """A four-step scale. More steps than this and nobody can tell them apart."""

    xs: str = "4px"
    sm: str = "8px"
    md: str = "12px"
    lg: str = "18px"


@dataclass(frozen=True)
class Radii:
    sm: str = "6px"
    md: str = "10px"
    pill: str = "999px"


@dataclass(frozen=True)
class Typography:
    """Sizes and letter-spacing for the three roles the interface actually uses."""

    label_size: str = "10px"
    label_spacing: str = ".08em"
    body_size: str = "13px"
    title_size: str = "15px"
    mono: str = "ui-monospace,SFMono-Regular,Menlo,monospace"


@dataclass(frozen=True)
class Design:
    """The whole system. Passed explicitly so a test can build a variant without patching globals."""

    palette: Palette = field(default_factory=Palette)
    spacing: Spacing = field(default_factory=Spacing)
    radii: Radii = field(default_factory=Radii)
    type: Typography = field(default_factory=Typography)

    # ---------------------------------------------------------------- roles
    def status_colour(self, status: str) -> str:
        """Map a domain status to a colour role.

        Unknown statuses are muted rather than accented: an unrecognised word should look like
        something the interface does not understand, not like good news.
        """
        return {
            "completed": self.palette.success,
            "passed": self.palette.success,
            "supported": self.palette.success,
            "clean": self.palette.success,
            "running": self.palette.accent,
            "in_progress": self.palette.accent,
            "draft": self.palette.accent,
            "awaiting_approval": self.palette.warning,
            "blocked": self.palette.warning,
            "needs_review": self.palette.warning,
            "failed": self.palette.danger,
            "blocking": self.palette.danger,
            "contradicted": self.palette.danger,
            "error": self.palette.danger,
        }.get(status.lower(), self.palette.neutral)


DEFAULT = Design()


# ---------------------------------------------------------------------------------------------
# Components
# ---------------------------------------------------------------------------------------------


def _style(pairs: dict[str, str | None]) -> str:
    return ";".join(f"{key}:{value}" for key, value in pairs.items() if value)


def card(
    body: str,
    *,
    title: str = "",
    subtitle: str = "",
    accent: str | None = None,
    design: Design = DEFAULT,
) -> str:
    """A surface with an optional title and an optional accent stripe.

    The accent is a left border rather than a background tint: a tinted card competes with the text
    for contrast, and every palette change then becomes a readability problem.
    """
    p, s, r = design.palette, design.spacing, design.radii
    head = ""
    if title:
        head = (
            f'<div style="{_style({"font-size": design.type.title_size, "font-weight": "600", "color": p.text_strong})}">'
            f"{escape(title)}</div>"
        )
    if subtitle:
        head += (
            f'<div style="{_style({"font-size": design.type.body_size, "color": p.text_muted, "margin-top": s.xs})}">'
            f"{escape(subtitle)}</div>"
        )
    return (
        f'<div style="{_style({"background": p.surface, "border": f"1px solid {p.border}", "border-left": f"3px solid {accent}" if accent else None, "border-radius": r.md, "padding": s.md, "margin": f"{s.sm} 0"})}">'
        f"{head}{body}</div>"
    )


def chip(text: str, *, tone: str = "neutral", design: Design = DEFAULT) -> str:
    """A small pill. Tones are roles, not colours."""
    colour = {
        "success": design.palette.success,
        "warning": design.palette.warning,
        "danger": design.palette.danger,
        "accent": design.palette.accent,
        "neutral": design.palette.text_muted,
    }.get(tone, design.palette.text_muted)
    return (
        f'<span style="{_style({"display": "inline-block", "padding": f"2px {design.spacing.sm}", "border-radius": design.radii.pill, "background": design.palette.surface_strong, "color": colour, "font-size": design.type.label_size, "font-weight": "600", "letter_spacing": design.type.label_spacing, "text-transform": "uppercase"})}">'
        f"{escape(text)}</span>"
    )


def status_chip(status: str, *, design: Design = DEFAULT) -> str:
    """A chip whose tone comes from the status role, so a status looks the same everywhere."""
    tone_by_colour = {
        design.palette.success: "success",
        design.palette.warning: "warning",
        design.palette.danger: "danger",
        design.palette.accent: "accent",
    }
    return chip(status.replace("_", " "), tone=tone_by_colour.get(design.status_colour(status), "neutral"), design=design)


def tile(
    label: str,
    value: str,
    *,
    colour: str | None = None,
    raw: bool = False,
    design: Design = DEFAULT,
) -> str:
    """A metric tile: a small label above a value meant to be compared across tiles.

    The value is escaped unless ``raw`` is set. It looks like a number and is usually one, which is
    exactly why it would be forgotten: a value that comes from a document title is user text.
    """
    rendered_value = value if raw else escape(value)
    return (
        f'<div style="{_style({"padding": f"{design.spacing.xs} {design.spacing.sm}", "border-radius": design.radii.sm, "background": design.palette.surface})}">'
        f'<div style="{_style({"font-size": design.type.label_size, "letter-spacing": design.type.label_spacing, "text-transform": "uppercase", "color": design.palette.text_muted})}">{escape(label)}</div>'
        f'<div style="{_style({"font-size": "14px", "font-weight": "600", "font-variant-numeric": "tabular-nums", "color": colour or design.palette.text})}">{rendered_value}</div>'
        "</div>"
    )


def progress(value: float, *, colour: str | None = None, design: Design = DEFAULT) -> str:
    """A bar. The value is clamped: a bar overflowing its track is a bug the reader cannot see."""
    clamped = max(0.0, min(100.0, value))
    return (
        f'<span style="{_style({"height": "5px", "border-radius": design.radii.pill, "background": design.palette.surface_strong, "overflow": "hidden", "display": "block"})}">'
        f'<span style="{_style({"display": "block", "height": "100%", "width": f"{clamped:.1f}%", "background": colour or design.palette.accent})}"></span>'
        "</span>"
    )


def empty_state(message: str, *, hint: str = "", design: Design = DEFAULT) -> str:
    """What to show where there is nothing.

    An empty area with no explanation reads as a failure. This says what is missing and, when it is
    known, what to do about it.
    """
    parts = [
        f'<div style="{_style({"padding": design.spacing.lg, "text-align": "center", "color": design.palette.text_muted, "background": design.palette.surface, "border-radius": design.radii.md})}">',
        f'<div style="{_style({"font-size": design.type.body_size})}">{escape(message)}</div>',
    ]
    if hint:
        parts.append(
            f'<div style="{_style({"font-size": design.type.label_size, "margin-top": design.spacing.xs, "color": design.palette.neutral})}">{escape(hint)}</div>'
        )
    parts.append("</div>")
    return "".join(parts)


def section(title: str, body: str, *, hint: str = "", design: Design = DEFAULT) -> str:
    """A titled region of a page."""
    head = (
        f'<div style="{_style({"font-size": design.type.label_size, "letter-spacing": design.type.label_spacing, "text-transform": "uppercase", "color": design.palette.text_muted, "margin": f"{design.spacing.md} 0 {design.spacing.sm}"})}">'
        f"{escape(title)}</div>"
    )
    extra = (
        f'<div style="{_style({"font-size": design.type.body_size, "color": design.palette.neutral, "margin-top": design.spacing.xs})}">{escape(hint)}</div>'
        if hint
        else ""
    )
    return f"<div>{head}{body}{extra}</div>"


def divider(design: Design = DEFAULT) -> str:
    return f'<hr style="{_style({"border": "none", "border-top": f"1px solid {design.palette.border}", "margin": f"{design.spacing.lg} 0"})}">'


def code(text: str, design: Design = DEFAULT) -> str:
    """Inline monospace, for ids and paths that a reader will copy."""
    return (
        f'<code style="{_style({"font-family": design.type.mono, "font-size": "12px", "background": design.palette.surface, "padding": "1px 5px", "border-radius": design.radii.sm})}">'
        f"{escape(text)}</code>"
    )
