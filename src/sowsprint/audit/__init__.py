"""Audit a contract somebody else wrote.

Why this is not the existing Critic
-----------------------------------
The Critic in the pipeline is a judge of *our* draft: it compares headings against the template the
Architect produced, and a clause the template expects but the draft omits is a finding. Handed a
contract from another party — which has its own structure, its own numbering and no relationship to
our template — it reports every clause as missing and scores the document zero.

That is a failure of the audit, not of the contract. This module audits documents it did not write,
so it cannot use a template at all. Every check here reads the document's own text and asks whether
it is *internally* sound:

* ambiguous language that makes an obligation unenforceable;
* obligations with no deadline, threshold or measure;
* clauses that are empty or nearly so;
* broken numbering, which is how cross-references fail in practice;
* missing categories that any commercial contract needs, detected by subject matter rather than by
  the heading somebody chose for it.

What it deliberately does not do
--------------------------------
* It never modifies the source. Suggested edits are text, not patches.
* It never generates a delivery plan and never provisions anything. An audit is read-only.
* It does not decide whether the deal is a good one. It cannot: that is a judgement about
  commercial intent, not about the text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum


class Severity(str, Enum):
    BLOCKING = "blocking"
    ADVISORY = "advisory"


class FindingKind(str, Enum):
    AMBIGUOUS = "ambiguous_language"
    UNQUANTIFIED = "unquantified_obligation"
    EMPTY = "empty_clause"
    NUMBERING = "numbering"
    MISSING_CATEGORY = "missing_category"
    UNREADABLE = "unreadable"


@dataclass(frozen=True)
class Clause:
    """One numbered or headed block of the document, with a stable identifier."""

    clause_id: str
    heading: str
    body: str
    #: 1-based position in the source, so a reader can find it in their own file.
    position: int
    #: 1 for a document title, 2 or more for a section. A title with no body is not an empty
    #: clause — it is a title — and reporting it as one teaches the reader to ignore the check.
    level: int = 2

    @property
    def text(self) -> str:
        return f"{self.heading} {self.body}".strip()


@dataclass(frozen=True)
class Finding:
    kind: FindingKind
    severity: Severity
    clause_id: str
    detail: str
    suggestion: str = ""


@dataclass
class DocumentAudit:
    """The verdict on a document somebody else wrote."""

    clauses: list[Clause]
    findings: list[Finding] = field(default_factory=list)
    #: Formats understood, and therefore formats not. PDF is deliberately absent — see the notes.
    source_format: str = "markdown"
    #: What the parser could not represent, stated rather than silently dropped.
    limitations: list[str] = field(default_factory=list)

    @property
    def blocking(self) -> list[Finding]:
        return [f for f in self.findings if f.severity is Severity.BLOCKING]

    @property
    def advisory(self) -> list[Finding]:
        return [f for f in self.findings if f.severity is Severity.ADVISORY]

    @property
    def verdict(self) -> str:
        """`clean`, `blocking` or `incomplete` — the three states a caller can branch on."""
        if not self.clauses:
            return "incomplete"
        return "blocking" if self.blocking else "clean"


#: Language that makes an obligation unenforceable or a commitment untestable. Each phrase is here
#: because it appeared in a real clause, not because it sounds vague.
_AMBIGUOUS = (
    "tbd",
    "to be determined",
    "to be decided",
    "to be agreed",
    "as appropriate",
    "as needed",
    "as required",
    "reasonable efforts",
    "best efforts",
    "commercially reasonable",
    "and/or",
    "etc.",
    "and so on",
    "from time to time",
    "where possible",
    "if possible",
    "may at its discretion",
)

#: An obligation that binds somebody. If a clause contains one of these it should also contain a
#: deadline, a threshold or a measure — otherwise it cannot be tested for compliance.
_OBLIGATION = re.compile(r"\b(shall|must|will|agrees? to|is required to|undertakes? to)\b", re.I)

#: What makes an obligation testable: a number with a unit, a date, or a named measure.
_QUANTIFIER = re.compile(
    r"(\b\d+\s*(?:business\s+)?(?:day|week|month|year|hour|working\s+day)s?\b"
    r"|\bwithin\s+\d+"
    r"|\b\d+\s*%"
    r"|\b(?:no later than|by)\s+\d"
    r"|\bper\s+(?:annum|year|month)\b"
    r"|\b(?:each|every)\s+\w+\s+(?:day|week|month)\b)",
    re.I,
)

#: Categories any commercial contract carries, identified by subject rather than by heading. A
#: contract may call the payment section "Fees", "Consideration" or "Commercial Terms" — all three
#: satisfy it.
_CATEGORIES: dict[str, tuple[str, ...]] = {
    "payment": ("payment", "fee", "price", "invoice", "consideration", "remuneration", "charge"),
    "term and termination": ("termination", "terminate", "expiry", "expiration", "duration", "term of"),
    "liability": ("liability", "liable", "indemnif", "indemnity"),
    "confidentiality": ("confidential", "non-disclosure", "nda"),
    "data protection": ("personal data", "gdpr", "data protection", "processor", "controller"),
    "governing law": ("governing law", "jurisdiction", "governed by", "laws of"),
}

#: A clause shorter than this, excluding its heading, carries no usable obligation.
_MIN_BODY = 25


def _looks_like_heading(line: str) -> tuple[bool, str, int]:
    """Recognise the heading shapes that appear in contracts people actually send.

    Returns ``(is_heading, title, level)``. Level 1 is a document title; a title carries no
    obligation, so an empty one is not a defect.
    """
    stripped = line.strip()
    if not stripped:
        return False, "", 0
    if stripped.startswith("##"):
        return True, stripped.lstrip("#").strip(), 2
    if stripped.startswith("#"):
        return True, stripped.lstrip("#").strip(), 1
    # "1. Payment", "2.3 Termination", "ARTICLE 4 — Liability", "Section 5 Fees"
    # "1. Fees", "1.2 Termination", "2.3.1 Duration" — the trailing dot after a top-level number
    # is what Word produces and what most contracts use. Without it this branch never matched a
    # real document, and the bug was invisible while every test fed it Markdown headings.
    if re.match(r"^(\d+(?:\.\d+)*\.?)\s+\S", stripped) and len(stripped) < 120:
        return True, stripped, 2
    if re.match(r"^(article|section|clause)\s+\d+", stripped, re.I) and len(stripped) < 120:
        return True, stripped, 2
    if stripped.isupper() and 3 < len(stripped) < 90:
        return True, stripped, 2
    return False, "", 0


def parse_markdown(text: str) -> DocumentAudit:
    """Split a Markdown or plain-text contract into clauses."""
    clauses: list[Clause] = []
    heading = ""
    level = 2
    body: list[str] = []
    position = 0
    limitations: list[str] = []

    def flush() -> None:
        nonlocal body, heading, position
        if not heading and not body:
            return
        # Text before the first heading is the document's title, not a clause without a name.
        # Treating it as a clause made every Word document report an empty clause at the top,
        # which is exactly the false positive that teaches a reader to ignore the check.
        clause_level = level if heading else 1
        position += 1
        clauses.append(
            Clause(
                clause_id=f"c{position:03d}",
                heading=heading,
                body=" ".join(body).strip(),
                position=position,
                level=clause_level,
            )
        )
        body = []

    for line in text.splitlines():
        is_heading, title, heading_level = _looks_like_heading(line)
        if is_heading:
            flush()
            heading = title
            level = heading_level
            continue
        if line.strip():
            body.append(line.strip())
    flush()

    if not clauses:
        limitations.append("no headings or numbered clauses were recognised")
    if re.search(r"<table", text, re.I) or "|" in text:
        limitations.append("tables are flattened to text; row structure is not preserved")
    if text.strip() and not any(c.body for c in clauses):
        limitations.append("the document contains text but no clause bodies followed a heading")

    audit = DocumentAudit(clauses=clauses, source_format="markdown", limitations=limitations)
    audit.findings = _check(audit)
    return audit


def parse_docx(path) -> DocumentAudit:
    """Split a Word document into clauses.

    Only paragraph text is read. Tables, headers, footers, comments and tracked changes are not,
    and the limitation is reported rather than left for the reader to discover.
    """
    try:
        import docx  # optional dependency, imported only when a DOCX is audited
    except ImportError as exc:  # pragma: no cover - exercised only without the extra installed
        raise RuntimeError(
            "DOCX support needs python-docx: pip install 'sowsprint[docx]'"
        ) from exc

    document = docx.Document(str(path))
    text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    audit = parse_markdown(text)
    audit.source_format = "docx"
    if document.tables:
        audit.limitations.append(
            f"{len(document.tables)} table(s) were not read; the audit saw paragraph text only"
        )
    if document.inline_shapes:
        audit.limitations.append(
            f"{len(document.inline_shapes)} embedded object(s) were not read"
        )
    return audit


def _check(audit: DocumentAudit) -> list[Finding]:
    """Run every template-independent check over the parsed document."""
    findings: list[Finding] = []
    whole = " ".join(clause.text for clause in audit.clauses).lower()

    for clause in audit.clauses:
        text = clause.text
        lowered = text.lower()

        if clause.level == 1:
            # A document title, with or without a body. It states no obligation and cannot be
            # defective; checking it produced an empty-clause finding on every Word document.
            continue

        if len(clause.body) < _MIN_BODY:
            findings.append(
                Finding(
                    kind=FindingKind.EMPTY,
                    severity=Severity.BLOCKING,
                    clause_id=clause.clause_id,
                    detail=f"clause body is {len(clause.body)} characters",
                    suggestion="state the obligation, or remove the empty heading",
                )
            )
            continue

        for phrase in _AMBIGUOUS:
            if phrase in lowered:
                findings.append(
                    Finding(
                        kind=FindingKind.AMBIGUOUS,
                        severity=Severity.BLOCKING,
                        clause_id=clause.clause_id,
                        detail=f"contains '{phrase}', which cannot be enforced as written",
                        suggestion=f"replace '{phrase}' with a stated standard, threshold or date",
                    )
                )

        if _OBLIGATION.search(text) and not _QUANTIFIER.search(text):
            findings.append(
                Finding(
                    kind=FindingKind.UNQUANTIFIED,
                    severity=Severity.ADVISORY,
                    clause_id=clause.clause_id,
                    detail="imposes an obligation with no deadline, threshold or measure",
                    suggestion="attach a period, a figure or a named standard so compliance is testable",
                )
            )

    findings.extend(_check_numbering(audit.clauses))
    findings.extend(_check_categories(whole))
    return findings


def _check_numbering(clauses: list[Clause]) -> list[Finding]:
    """Duplicate clause numbers break cross-references; gaps usually mean a lost section."""
    findings: list[Finding] = []
    seen: dict[str, str] = {}
    for clause in clauses:
        # Same tolerance as the heading detector: "3. Insurance" is as valid a number as
        # "3.2 Insurance", and the first version of this check silently matched neither.
        match = re.match(r"^(\d+(?:\.\d+)*)\.?\s", clause.heading)
        if not match:
            continue
        number = match.group(1)
        if number in seen:
            findings.append(
                Finding(
                    kind=FindingKind.NUMBERING,
                    severity=Severity.BLOCKING,
                    clause_id=clause.clause_id,
                    detail=f"clause number {number} also appears at {seen[number]}",
                    suggestion="renumber, or a cross-reference to this clause is ambiguous",
                )
            )
        else:
            seen[number] = clause.clause_id
    return findings


def _check_categories(whole_text: str) -> list[Finding]:
    """A commercial contract missing a whole subject is a finding even if it is well written."""
    findings: list[Finding] = []
    for category, markers in _CATEGORIES.items():
        if not any(marker in whole_text for marker in markers):
            findings.append(
                Finding(
                    kind=FindingKind.MISSING_CATEGORY,
                    severity=Severity.BLOCKING,
                    clause_id="document",
                    detail=f"no clause addresses {category}",
                    suggestion=f"add a {category} clause, or state explicitly that it is out of scope",
                )
            )
    return findings


def audit_text(text: str) -> DocumentAudit:
    """Audit a contract supplied as text."""
    return parse_markdown(text)


def audit_file(path) -> DocumentAudit:
    """Audit a contract from disk, choosing the parser by extension."""
    import pathlib

    file_path = pathlib.Path(path)
    suffix = file_path.suffix.lower()
    if suffix == ".docx":
        return parse_docx(file_path)
    if suffix in {".md", ".markdown", ".txt"}:
        return parse_markdown(file_path.read_text(encoding="utf-8"))
    raise ValueError(
        f"unsupported format {suffix!r}: this reads .md, .markdown, .txt and .docx. "
        "PDF is not supported — extracting text from a PDF loses the clause structure the "
        "audit depends on, and a silently degraded parse is worse than a refusal."
    )
