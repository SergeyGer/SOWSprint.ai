"""Relationships are recorded where the text supports them, and not elsewhere.

Two failures this guards against, in opposite directions:

* **missing a relationship** — a definition in section 1 and an obligation in section 7 that uses
  the term have no textual connection, so a retriever surfaces the obligation and never the
  definition, and nothing says anything is missing;
* **inventing one** — the specification forbids inferred relationships, and a link nobody can trace
  to a phrase in the text is worse than no link, because it looks like evidence.
"""

from __future__ import annotations

from sowsprint.rag.discursive import (
    chunk_discursive,
    defined_term,
    link_chunks,
)

DOCUMENT = """## 1. Definitions

"Personal Data" means any information relating to an identified natural person.

## 2. Processing

2.1 The Supplier shall process Personal Data only on documented instructions from the Client.

2.2 The Supplier shall not transfer Personal Data outside the EU unless Section 9 applies.
"""


def _chunks():
    return chunk_discursive(DOCUMENT, parent_id="doc-1")


class TestDefinitions:
    def test_a_definition_is_recognised(self) -> None:
        assert defined_term('"Personal Data" means any information relating to a person.') == "Personal Data"

    def test_a_statement_that_is_not_a_definition_yields_nothing(self) -> None:
        assert defined_term("The Supplier shall process Personal Data.") == ""

    def test_a_use_points_at_its_definition(self) -> None:
        chunks = _chunks()
        definition = next(c for c in chunks if "definition" in c.roles)
        obligation = next(c for c in chunks if "Personal Data" in c.text and "definition" not in c.roles)
        defined_by = [link for link in obligation.links if link.kind == "defined_by"]
        assert defined_by
        assert defined_by[0].target_chunk_id == definition.chunk_id

    def test_the_definition_does_not_link_to_itself(self) -> None:
        chunks = _chunks()
        definition = next(c for c in chunks if "definition" in c.roles)
        assert not [link for link in definition.links if link.kind == "defined_by"]

    def test_a_term_nobody_defines_produces_no_link(self) -> None:
        chunks = chunk_discursive(
            "## 1. Fees\nThe Supplier shall invoice within 30 days for Services delivered.",
            parent_id="d",
        )
        assert not [link for c in chunks for link in c.links if link.kind == "defined_by"]


class TestConstraints:
    def test_an_exception_links_to_the_obligation_it_limits(self) -> None:
        chunks = _chunks()
        exception = next(c for c in chunks if "exception" in c.roles)
        limits = [link for link in exception.links if link.kind == "limits"]
        assert limits
        previous = next(c for c in chunks if c.chunk_id == limits[0].target_chunk_id)
        assert "obligation" in previous.roles

    def test_a_condition_links_to_what_it_conditions(self) -> None:
        document = (
            "## 1. Payment\n\n1.1 The Client shall pay EUR 120,000 within 30 days.\n\n"
            "1.2 This is conditional upon delivery, provided that the Supplier has invoiced.\n"
        )
        # min_chars=10 keeps the two short clauses apart: the merge-forward rule is separate from
        # linking, and a merged span carries both roles with nobody left to point at.
        chunks = chunk_discursive(document, parent_id="d", min_chars=10)
        conditional = next(c for c in chunks if "conditions" in c.roles or "condition" in c.roles)
        assert [link for link in conditional.links if link.kind == "conditions"]

    def test_an_obligation_does_not_link_to_anything_by_role(self) -> None:
        """Only the qualifying span points at the qualified one; nothing is inferred from meaning."""
        chunks = _chunks()
        plain = next(c for c in chunks if c.roles == ("obligation",))
        assert not [link for link in plain.links if link.kind in {"limits", "conditions"}]


class TestScopeOfLinks:
    def test_a_relation_is_not_made_across_sections(self) -> None:
        document = (
            "## 1. Fees\nThe Client shall pay within 30 days.\n\n"
            "## 2. Liability\n2.1 Liability is excluded, except for fraud.\n"
        )
        chunks = chunk_discursive(document, parent_id="d")
        across = [
            link
            for chunk in chunks
            for link in chunk.links
            if link.kind == "limits"
            and any(
                other.chunk_id == link.target_chunk_id and other.section_path != chunk.section_path
                for other in chunks
            )
        ]
        assert across == []

    def test_an_unresolved_clause_reference_is_still_recorded(self) -> None:
        chunks = _chunks()
        references = [link for c in chunks for link in c.links if link.kind == "refers_to"]
        assert references
        assert any(link.resolved is False for link in references)

    def test_linking_does_not_drop_a_chunk(self) -> None:
        before = chunk_discursive(DOCUMENT, parent_id="d")
        after = link_chunks(before)
        assert [c.chunk_id for c in before] == [c.chunk_id for c in after]

    def test_linking_is_idempotent_in_effect(self) -> None:
        once = link_chunks(chunk_discursive("## 1. A\nThe Supplier shall act within 5 days.", parent_id="d"))
        twice = link_chunks(once)
        assert [len(c.links) for c in once] == [len(c.links) for c in twice]


class TestCarriedIntoIngestion:
    def test_links_survive_conversion_to_an_indexable_chunk(self) -> None:
        from sowsprint.rag.discursive import chunk_for_index

        chunks, strategy = chunk_for_index(DOCUMENT, parent_id="d", strategy="discursive")
        assert strategy == "discursive"
        kinds = {kind for chunk in chunks for kind, _, _ in chunk.links}
        assert "defined_by" in kinds
