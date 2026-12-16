"""The audit may cite only the authorised customer's corpus (Journey B, issue #197)."""

from __future__ import annotations

import pathlib

from sowsprint.mcp.tools import _search


def test_search_is_restricted_to_the_requested_customer() -> None:
    hits = _search("records retention deletion", customer="DEMO-IND", limit=10)
    assert hits, "expected the DEMO-IND corpus to answer a retention query"
    assert all(passage.chunk_id.startswith("DEMO-IND") for passage in hits)


def test_without_a_customer_the_search_spans_every_customer() -> None:
    unfiltered = _search("records retention deletion", limit=10)
    scoped = _search("records retention deletion", customer="DEMO-IND", limit=10)
    assert len(unfiltered) >= len(scoped)
    assert any(not passage.chunk_id.startswith("DEMO-IND") for passage in unfiltered)


def test_the_contract_text_does_not_widen_the_corpus() -> None:
    """Auditing a DEMO-FIN contract against DEMO-IND must not cite DEMO-FIN passages."""
    text = pathlib.Path(
        "data/customer_corpus/synthetic/DEMO-FIN/contracts/DEMO-FIN-ct-msa.md"
    ).read_text(encoding="utf-8")
    hits = _search(text[:400], customer="DEMO-IND", limit=10)
    assert all(passage.chunk_id.startswith("DEMO-IND") for passage in hits)


def test_an_unauthorised_customer_is_rejected_by_the_server() -> None:
    import pytest

    from sowsprint.mcp.tools import ToolError, audit_contract

    with pytest.raises(ToolError, match="not an authorised reference source"):
        audit_contract("The supplier retains records for 24 months.", customer="NOT-A-CUSTOMER")
