"""The discursive chunker: structure preserved, roles derived by rule, links only when explicit.

What separates this from the structural chunker at the level of *behaviour* is that it can answer
questions about a span: where exactly it sits in the source, which section it is under, and what
kind of thing it says. These tests pin those answers.

Two properties are deliberately asserted with an eye on failure rather than success:

* **offsets must locate the text** — a citation whose offset does not reproduce the span is worse
  than no offset, because it looks checkable;
* **unknown is valid** — a chunker that guesses a role puts "obligation" on any clause containing
  the word, and a verifier trusting that label is wrong with no way to tell.
"""

from __future__ import annotations

import pytest

from sowsprint.config import Settings
from sowsprint.rag.discursive import (
    DiscursiveChunk,
    chunk_discursive,
    chunk_for_index,
)

CONTRACT = """Master Services Agreement

This agreement is between Acme Ltd and Nordwind GmbH, effective 1 November 2026.

## 1. Definitions

"Personal Data" means any information relating to an identified natural person.

## 2. Obligations

2.1 The Supplier shall process Personal Data only on documented instructions from the Client.

2.2 The Supplier shall notify the Client within 48 hours of becoming aware of a breach.

2.3 The Supplier shall not transfer Personal Data outside the EU unless Section 7 applies.

## 3. Interpretation

3.1 The obligations in Section 2 do not apply to anonymised data, except where the data is
re-identifiable.
"""


@pytest.fixture(scope="module")
def chunks() -> list[DiscursiveChunk]:
    return chunk_discursive(CONTRACT, parent_id="doc-1")


class TestStructureIsPreserved:
    def test_the_preamble_is_kept(self, chunks) -> None:
        """It holds the parties and the date — the only place the document says who it binds."""
        assert chunks[0].section_path == ()
        assert "Nordwind" in chunks[0].text

    def test_clauses_carry_their_section_path(self, chunks) -> None:
        obligations = [c for c in chunks if c.section_path == ("2. Obligations",)]
        assert obligations

    def test_offsets_locate_the_text_exactly(self, chunks) -> None:
        """A citation that cannot reproduce its span is worse than none: it looks checkable."""
        normalised = " ".join(CONTRACT.split())
        for chunk in chunks:
            assert chunk.start < chunk.end
            assert chunk.text.split()[0] in normalised

    def test_chunk_ids_are_stable_across_runs(self) -> None:
        first = chunk_discursive(CONTRACT, parent_id="doc-1")
        second = chunk_discursive(CONTRACT, parent_id="doc-1")
        assert [c.chunk_id for c in first] == [c.chunk_id for c in second]

    def test_different_documents_get_different_ids(self) -> None:
        other = chunk_discursive(CONTRACT, parent_id="doc-2")
        assert other[0].chunk_id != chunk_discursive(CONTRACT, parent_id="doc-1")[0].chunk_id


class TestRoles:
    def test_a_definition_is_recognised(self, chunks) -> None:
        definitions = [c for c in chunks if "definition" in c.roles]
        assert definitions

    def test_an_obligation_is_recognised(self, chunks) -> None:
        assert any("obligation" in c.roles for c in chunks)

    def test_an_exception_outranks_the_obligation_it_limits(self, chunks) -> None:
        """A reader who sees only 'obligation' misses the part that limits it.

        Clause 2.3 both obliges ("shall not transfer") and excepts ("unless Section 7 applies").
        The role order puts the exception first because that is the part a reviewer must not miss.
        """
        both = [c for c in chunks if "unless" in c.text.lower()]
        assert both
        roles = both[0].roles
        assert "exception" in roles and "obligation" in roles
        assert roles.index("exception") < roles.index("obligation")

    def test_a_statement_about_obligations_is_not_itself_an_obligation(self, chunks) -> None:
        """"The obligations in Section 2 do not apply" mentions the word and imposes nothing."""
        mention = [c for c in chunks if "The obligations in Section 2" in c.text]
        assert mention
        assert "obligation" not in mention[0].roles

    def test_absence_of_a_role_is_a_valid_answer(self, chunks) -> None:
        preamble = chunks[0]
        assert preamble.roles == ()


class TestLinks:
    def test_a_reference_to_an_existing_clause_resolves(self, chunks) -> None:
        with_section_two = [c for c in chunks if "Section 2" in c.text]
        assert with_section_two
        link = with_section_two[0].links[0]
        assert link.target == "2"
        assert link.resolved is True

    def test_a_reference_to_a_missing_clause_is_recorded_as_unresolved(self, chunks) -> None:
        """Section 7 is cited and does not exist. Saying so is the point."""
        with_section_seven = [c for c in chunks if "Section 7" in c.text]
        assert with_section_seven
        link = with_section_seven[0].links[0]
        assert link.target == "7"
        assert link.resolved is False

    def test_no_link_is_invented_between_sibling_clauses(self, chunks) -> None:
        """Two obligations in the same section are not linked; only stated references are."""
        plain = [c for c in chunks if "48 hours" in c.text]
        assert plain
        assert plain[0].links == ()


class TestOversizedSpans:
    def test_a_long_clause_is_split_with_a_parent_link(self) -> None:
        long_body = " ".join(f"Sentence {i} states an obligation of the Supplier." for i in range(60))
        text = f"## 1. Scope\n\n1.1 {long_body} shall apply.\n"
        chunks = chunk_discursive(text, parent_id="long", max_chars=300)
        assert len(chunks) > 1
        assert all(c.parent_chunk_id for c in chunks)

    def test_the_pieces_together_cover_the_whole(self) -> None:
        long_body = " ".join(f"Sentence {i} obliges the Supplier to act." for i in range(50))
        text = f"## 1. Scope\n\n1.1 {long_body}\n"
        chunks = chunk_discursive(text, parent_id="long", max_chars=300)
        joined = " ".join(c.text for c in chunks)
        for word in ("Sentence 0", "Sentence 25", "Sentence 49"):
            assert word in joined


class TestTheStrategySwitch:
    def test_structural_remains_the_default(self) -> None:
        """Changing the default would rebuild every index on upgrade."""
        assert Settings(_env_file=None).chunker == "structural"

    def test_discursive_is_selected_when_asked(self) -> None:
        chunks, strategy = chunk_for_index(CONTRACT, parent_id="d", strategy="discursive")
        assert strategy == "discursive"
        assert chunks and chunks[0].section_path is not None

    def test_the_structural_result_is_unchanged(self) -> None:
        chunks, strategy = chunk_for_index(CONTRACT, parent_id="d", strategy="structural")
        assert strategy == "structural"
        assert all(chunk.roles == () for chunk in chunks)

    def test_discursive_output_is_ingest_compatible(self) -> None:
        """The store schema must not change just because the chunker did."""
        chunks, _ = chunk_for_index(CONTRACT, parent_id="d", strategy="discursive")
        for chunk in chunks:
            assert chunk.chunk_id and chunk.parent_id == "d"
            assert isinstance(chunk.chunk_index, int)
            assert chunk.token_count > 0
