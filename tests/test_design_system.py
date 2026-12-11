"""The design system: tokens by role, components that escape, output that is deterministic.

The components exist because the alternative — inline styles at every call site — cannot enforce
agreement. These tests pin the three properties that make that claim true:

* every string that came from a user is escaped (Chainlit renders message content as raw HTML);
* a status looks the same wherever it is rendered, because the colour comes from the role;
* the same input produces the same output, which is what makes the components testable at all.
"""

from __future__ import annotations

from sowsprint.ui.design import (
    DEFAULT,
    Design,
    Palette,
    card,
    chip,
    code,
    divider,
    empty_state,
    escape,
    progress,
    section,
    status_chip,
    tile,
)


class TestEscaping:
    def test_a_document_title_cannot_inject_html(self) -> None:
        rendered = card("body", title='<script>alert("x")</script>')
        assert "<script>" not in rendered
        assert "&lt;script&gt;" in rendered

    def test_an_attribute_quote_cannot_break_out(self) -> None:
        assert '"' not in escape('a"b')

    def test_every_text_component_escapes(self) -> None:
        # `card`'s body is markup by design -- it is composed from other components. Its title and
        # subtitle are text, and those are what must be escaped.
        payload = "<b>bold</b>"
        for rendered in (
            card("", title=payload, subtitle=payload),
            chip(payload),
            status_chip(payload),
            tile(payload, payload),
            section(payload, "", hint=payload),
            code(payload),
        ):
            assert "<b>" not in rendered

    def test_none_renders_as_nothing_rather_than_none(self) -> None:
        assert escape(None) == ""


class TestColourByRole:
    def test_a_status_has_one_colour_everywhere(self) -> None:
        """The two chips must agree, or the same word means two things on one screen."""
        design = DEFAULT
        assert design.status_colour("completed") == design.palette.success
        assert design.status_colour("blocked") == design.palette.warning
        assert design.status_colour("failed") == design.palette.danger

    def test_an_unknown_status_is_muted_not_accented(self) -> None:
        """An unrecognised word should look unrecognised, not like good news."""
        assert DEFAULT.status_colour("quantum") == DEFAULT.palette.neutral

    def test_the_chip_uses_the_role_colour(self) -> None:
        rendered = status_chip("failed")
        assert DEFAULT.palette.danger in rendered

    def test_a_custom_palette_changes_the_output(self) -> None:
        """One edit to the palette, every component follows — that is the point of tokens."""
        custom = Design(palette=Palette(success="#000001"))
        assert "#000001" in status_chip("completed", design=custom)
        assert "#000001" not in status_chip("completed")

    def test_an_accent_stripe_carries_the_status_colour(self) -> None:
        from sowsprint.ui.documents import DocumentSummary, document_card

        rendered = document_card(DocumentSummary("r1", "T", status="failed"))
        assert DEFAULT.palette.danger in rendered


class TestDeterminism:
    def test_the_same_input_produces_the_same_string(self) -> None:
        first = card("body", title="t", subtitle="s")
        second = card("body", title="t", subtitle="s")
        assert first == second

    def test_no_component_reads_the_clock(self) -> None:
        """A timestamp inside a component would make every render differ and every test flaky."""
        import inspect

        from sowsprint.ui import design as module

        source = inspect.getsource(module)
        for forbidden in ("datetime.now", "time.time", "uuid4"):
            assert forbidden not in source


class TestComponents:
    def test_progress_clamps_out_of_range_values(self) -> None:
        """A bar wider than its track is a defect the reader sees but cannot name."""
        assert "width:100.0%" in progress(150)
        assert "width:0.0%" in progress(-20)

    def test_tiles_are_tabular(self) -> None:
        """Numbers in a column must line up or they cannot be compared at a glance."""
        assert "tabular-nums" in tile("Tokens", "1,204")

    def test_an_empty_state_says_what_to_do(self) -> None:
        rendered = empty_state("No contracts yet.", hint="Describe what needs scoping.")
        assert "No contracts yet." in rendered
        assert "Describe" in rendered

    def test_an_empty_state_without_a_hint_still_renders(self) -> None:
        assert "Nothing" in empty_state("Nothing")

    def test_a_divider_is_a_divider(self) -> None:
        assert "<hr" in divider()


class TestNoHardcodedColourOutsideThePalette:
    def test_the_palette_is_the_only_place_a_hex_lives(self) -> None:
        """A hex literal in a component drifts from the palette the first time the palette moves."""
        import inspect
        import re
        import sys


        pattern = re.compile(r"#[0-9a-fA-F]{6}")

        def code_lines(source: str) -> list[str]:
            """Source lines that could carry a colour: not the docstring, not a comment."""
            body = source.split('"""', 2)[-1] if source.count('"""') >= 2 else source
            return [line for line in body.splitlines() if not line.strip().startswith("#")]

        design_source = inspect.getsource(sys.modules['sowsprint.ui.design'])
        palette_block = design_source[
            design_source.index("class Palette") : design_source.index("class Spacing")
        ]
        outside = [
            hex_value
            for line in code_lines(design_source.replace(palette_block, ""))
            for hex_value in pattern.findall(line)
        ]
        assert not outside, f"hex colours outside the palette: {outside}"
        assert not [
            value
            for line in code_lines(inspect.getsource(sys.modules['sowsprint.ui.documents']))
            for value in pattern.findall(line)
        ]


class TestTheEmptyIndexActuallyRenders:
    """The empty state is what a first-time user sees, and it was the one path with no test.

    CodeQL caught a call with a second positional argument to a keyword-only parameter — a crash on
    the first screen of the product, invisible because `render_document_index([])` was never called.
    """

    def test_an_empty_index_renders_without_raising(self) -> None:
        from sowsprint.ui.documents import render_document_index

        rendered = render_document_index([])
        assert rendered
        assert "No contracts yet" in rendered

    def test_an_empty_index_says_what_to_do_next(self) -> None:
        from sowsprint.ui.documents import render_document_index

        assert "Describe" in render_document_index([])

    def test_a_non_empty_index_does_not_show_the_empty_state(self) -> None:
        from sowsprint.ui.documents import DocumentSummary, render_document_index

        rendered = render_document_index([DocumentSummary("r1", "Contract A")])
        assert "No contracts yet" not in rendered
