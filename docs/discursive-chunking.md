# Discursive chunking

Splitting a contract by what it says about itself. RAG-101 (#64).

---

## Why the existing chunker is not enough

`chunking.chunk_document` splits on clause boundaries and packs by size. It is good at producing
retrievable units of a predictable length, and it is blind to what those units **are**.

That blindness costs twice in an audit:

* a condition attached to an obligation lands in a different chunk, so a verifier reading the
  obligation cannot see the `provided that` that limits it;
* a definition lives in section 1 and an obligation using the term lives in section 7, with no
  record of any relationship — the retriever may surface the obligation and never the definition,
  and nothing says anything is missing.

## What the discursive chunker keeps

| Property | Why it matters |
| :-- | :-- |
| Exact offsets into the source | a citation can quote the span and be checked |
| Section path, outermost first | a finding can say where in the document it sits |
| Paragraph index | two clauses in one paragraph are distinguishable |
| Discourse roles | what kind of statement this is |
| Cross-references | which links the text actually states, and whether they resolve |

## Roles, by rule

| Role | Recognised by |
| :-- | :-- |
| exception | `except`, `unless`, `other than`, `save for`, `excluding` |
| condition | `provided that`, `subject to`, `on condition`, `where the` |
| exclusion | `shall not`, `may not`, `does not include`, `no … shall` |
| definition | `means`, `is defined as`, `refers to`, `has the meaning` |
| assumption | `assume`, `it is assumed`, `for the purposes of` |
| deliverable | `deliver`, `provide`, `supply`, `milestone` |
| obligation | `shall`, `must`, `is required to`, `undertakes to`, `agrees to` |

**Order is precedence.** A clause that both obliges and excepts is listed as `exception` first,
because the exception is the part a reviewer must not miss.

**Unknown is a valid answer.** A chunker that guesses puts "obligation" on any clause containing
the word — including `The obligations in Section 2 do not apply`, which states nothing of the kind.
The tests assert that this clause comes back with no obligation role at all.

## Links, only when stated

Four kinds, each created only where the text supports it:

| Kind | Created when |
| :-- | :-- |
| `refers_to` | a named clause reference — `Section 5`, `Clause 3.2`, `Article 7`, `§ 4`, `paragraph 2` |
| `defined_by` | a span uses a term that another span defines |
| `conditions` | a span carries a condition role, and an obligation precedes it **in the same section** |
| `limits` | a span carries an exception or exclusion role, and an obligation precedes it in the same section |

A `refers_to` whose target clause exists is marked resolved; one pointing at a clause the document
does not contain is recorded as **unresolved**. That second case is the useful one: a contract
citing a section that does not exist is a defect nobody notices by reading.

### Why `defined_by` matters

A definition in section 1 and an obligation in section 7 that uses the term have **no textual
connection**. A retriever can surface the obligation and never the definition, and nothing records
that anything is missing. The link is created from the *use* to the *definition*, and only when the
term appears verbatim.

### Why the constraint links stop where they do

`conditions` and `limits` are structural, not semantic: they require both spans to be in the same
section and the second to carry the corresponding role. Anything beyond that is interpretation, and
the specification forbids inferred relationships — a link nobody can trace to a phrase in the text
is worse than no link, because it looks like evidence.

Two obligations in the same section remain unrelated. They merely share a heading.

### Short clauses merge before linking

A span below `MIN_CHUNK_CHARS` is merged forward, so a very short obligation and the exception that
follows it become one chunk carrying both roles — with nobody left to point at. That is the merge
rule doing its job (a dangling proviso with no rule to qualify is worse), and it means constraint
links exist only between spans that survived merging.

## Oversized spans

A span longer than `MAX_CHUNK_CHARS` is split on **sentence boundaries**, and every piece carries
`parent_chunk_id` pointing at the whole. The limit is a budget, not a semantic boundary, so the
pieces remember where they came from rather than pretending to be complete clauses.

## The switch, and the fallback

```bash
SOWSPRINT_CHUNKER=structural   # default, unchanged behaviour
SOWSPRINT_CHUNKER=discursive    # offsets, section paths, roles, links
```

`structural` stays the default: changing it would rebuild every existing index on upgrade, for a
benefit that has not yet been measured against retrieval quality.

A discursive pass that produces nothing — a document with no recognisable structure — **falls back
to the structural splitter**, and the fallback is logged per document with the entry id. A document
that fell back is one the parser did not understand, and that is worth knowing one document at a
time rather than in aggregate.

## Defects found while building it

| Symptom | Cause |
| :-- | :-- |
| The whole document came back as two chunks | any line starting with `2.1` was treated as a heading, so every numbered clause became an empty section |
| Tests asserting obligations failed on a correct clause | the test assumed "The obligations in Section 2" was itself an obligation |

The first is the one to remember: a heading detector that accepts a number at the start of a line
turns a contract into a table of contents. The distinguishing marks are length, absence of a
terminal full stop, and absence of a verb of obligation.

## Coverage

92% statements and branches on `discursive.py`, against the 85% the specification asks for.

## What is not done

The specification describes model labelling of discourse roles as a later, optional step **behind a
provider policy**. There is no such policy yet, so there is no model here — every tag comes from a
rule over the text, which is why the output is deterministic and can be checked by reading the span
it points at.

Human-labelled coherence tests are also not done: they need an annotated set, which is RAG-100's
remaining work rather than a parser feature.
