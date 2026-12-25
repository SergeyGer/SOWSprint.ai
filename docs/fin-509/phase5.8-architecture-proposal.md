# Phase 5.8E — architecture proposal for deterministic repair

The Phase 5.7/5.8 work showed three avoidable sources of rework: a clause edited by an answer while its summary,
trigger or appendix drifted; a resolved finding returning under new wording; and an audit verdict that could not be
reconstructed from its own findings. The proposal below keeps the language model for the genuinely non-deterministic
drafting judgments and moves everything that can be derived from saved data into deterministic code.

## 1. Deterministic assembly of standard clauses from verified templates

Keep a versioned library of the standard clause and schedule templates (data protection, liability, acceptance,
termination, AI Act, etc.). A template declares:

- the clause/schedule slots and structured fields it owns;
- the permitted source ids/answers that may fill each slot;
- which adjoining fields must move with it (see §3); and
- validation predicates (numbers, citation support, required phrases, prohibited changes).

A template is assembled only when its content is fully derivable from a stored customer answer, an approved source
passage or another confirmed template. The model is used for non-standard drafting and for reconciliation of
free-text clauses, not for re-typing boilerplate that already exists. The template output still goes through the same
targeted validator and a fresh audit; "template" is not a substitute for verification. Phase 5.8C's deterministic
Clause 10.2(g), Clause 15.6 and Clause 22/Schedule 5 edits are a small, auditable instance of this pattern.

## 2. Carrying confirmed fixes across iterations

Store every fix in a ledger keyed by a stable identity: the finding's requirement/topic identity plus the normalized
location, not merely its sentence. Each entry records the source revision, the exact edit, the answer/source ids
that authorised it, the fresh audit that confirmed it, and the document digest it was applied to.

The next revision starts from the current working revision and carries in only entries whose confirmation is still
valid (same source ids, same template version, no conflicting later edit). A rejected candidate is not promoted and
its document is not used as the working base; its *confirmed* edits may be re-proposed against the working base
after re-validation. This is what the Phase 5.8C plan prepares for the synthetic scenario: the fixes are explicit
targets, not an instruction to regenerate the document.

## 3. Auto-sync of related clauses and appendices

Model the contract as a dependency graph, not as a list of independent strings. At minimum:

- clause body ↔ structured field summary (`acceptance_process`, `intellectual_property`, `termination`);
- clause body ↔ payment-schedule trigger and milestone fields;
- clause body ↔ Schedule 3 processing particulars and Schedule 5 liability caps;
- clause citations ↔ compliance notes.

A change to one node marks its dependants dirty. The deterministic stage either regenerates a dependant from the
same answer/source or fails the candidate. The existing `review/consistency.py` checks are the seed; Phase 5.8C adds
the compliance-note rule that no note may claim "no citation" for a clause that actually cites a source. Both checks
run before any paid Critic call. The rule is conservative: unresolved sync is a rejection, not an LLM prompt.

## 4. Separating customer commercial decisions from technical fixes

Use two different ledgers and two different authorities:

- **Commercial decision ledger** — only the verbatim stored customer answers. An answer can authorise a clause,
  structured field, payment trigger or schedule; a free-text instruction cannot.
- **Technical fix plan** — approved source passages, mandatory-topic rules and deterministic templates. It can
  authorise only the narrow listed technical targets. It cannot approve a liability figure, price, milestone fee,
  currency or payment percentage; it may only mark an unconfirmed limit `TO BE CONFIRMED BY CLIENT` and record the
  legal-review requirement.

If a question needs commercial or organisational data, it becomes a clarification request and stops the automatic
path. If it is a technical gap that a responsible specialist must confirm (sub-processor names/authorities, AI Act
deployment conditions, counsel review), it becomes an explicit human gate in the plan. Document quality, candidate
acceptance, human approval and publication eligibility remain five separate fields; a good document score never
grants human approval or publication. The Phase 5.8C plan implements this separation for the scenario's §4, §10,
§14, §15.6 and §22/Schedule 5 targets.

## 5. Preventing recurrence of resolved findings

A "resolved" result is only safe when the *requirement*, not the sentence, is gone. Add a resolution ledger with a
requirement/topic signature and a regression check that runs on every candidate:

- old finding key + normalized location + requirement signature;
- the exact evidence/source ids that supported its repair;
- a regression predicate or an audit probe to re-check the requirement;
- a rule that a rewording/location move cannot dispose of the finding without a semantic identity match.

The REL-5 case is the cautionary example: tracking marked the combined parent finding `14, 15; REL-5` resolved while
the rewritten `22 and Schedule 5` finding still carried the unconfirmed liability cap. Requirement-level identity
(or a two-record resolution entry for the two elements) would have kept REL-5 open. Regression checks should also
flag a previously fixed requirement that reappears in a new location as `Reintroduced`, not `New`, so the next
iteration does not pay for it twice.

## 6. Stop criteria when a cycle makes no progress

Stop the automatic cycle, keep the working revision, and report the reason when any of the following holds:

1. **No removal:** the candidate removes no specific defect under tracking (`removed` is empty).
2. **New blocker:** a new blocking finding appears or an existing one escalates under the mandatory rules.
3. **No progress on the same requirement:** the top unresolved requirement survives N consecutive cycles with no
   reduction in its mandatory findings (the ledger records the count rather than just the finding text).
4. **Unresolved human gate:** a required clarification, sub-processor confirmation, AI Act determination or
   qualified-counsel review is missing. Do not answer it with an invented fact.
5. **Budget/authorisation exhausted:** the authorised cycle or spend is used. No silent retry.

A document-quality FAIL is not itself a stop: an improving intermediate may be accepted under #324 while approval
and publication remain blocked. The stop is about *progress toward removal of the blocking requirements*, which is
computable from the same tracking and severity rules. Every stop writes the reason, the remaining findings and the
next authorisation needed into the run report, so the next human decision is explicit rather than inferred.
