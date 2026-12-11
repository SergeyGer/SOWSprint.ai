# Negotiation playbooks

#25. What to do about each clause when the other side pushes.

---

## Why the audit is not enough

An audit says what is wrong with a clause. A legal operations team needs the next sentence: *if they
reject this, what do we accept instead, and who has to approve it?*

So each clause gets a position:

| Field | Source |
| :-- | :-- |
| **Preferred** | the clause as drafted |
| **Fallback** | a corpus passage expressing a weaker but acceptable form |
| **Non-negotiable** | whether the cited passage states an unconditional obligation |
| **Escalation trigger** | the point past which the fallback stops being acceptable |

The last one is the field that makes a playbook worth having: **a fallback without an escalation
trigger is an invitation to concede past the compliance line.**

## Fallback language is retrieved, not written

```
| Clause | Negotiability | Fallback | Escalation trigger |
| 7.2 | negotiable | Term and termination. Either party may terminate for convenience on 30 days written notice. | escalate if ... |
| 4.2 | non_negotiable | _none — the cited passage states an unconditional obligation_ | any weakening: needs legal sign-off |
```

Every fallback carries the same citation discipline as the contract itself:

```
Citations: `DEMO-FIN-ct-msa §2`
```

A fallback written by a model would read plausibly and be untraceable — which is the failure mode of
every generated playbook.

## A defect the first version had

The first ranking picked the passage with the **most topical overlap** as the fallback. For a retention
clause that meant quoting the clause's own hard obligation back at itself:

```
4.2  fallback: "Customer records must be deleted within 12 months…"   ← the preferred position
```

That is not a concession, it is the position we already hold. The ranking now weights **softness
first, overlap second**, and skips any passage that merely contains the preferred text.

The corrected output names the truth instead: a clause whose cited passage states an unconditional
obligation has **no fallback**, is marked `non_negotiable`, and says why.

## Every clause has an entry, or says why not

Coverage is published, and a clause without a fallback carries a `reason`:

> _none — the cited passage states an unconditional obligation, so this is a requirement rather than a
> position_

**A gap is a decision for a person rather than an omission**, and the limitation block says so.

## Exported alongside the SOW

Two new artifact kinds — `playbook_markdown` and `playbook_json` — written by the same bundle renderer
that writes the statement of work:

```
✓ playbook_markdown → negotiation_playbook.md  | 1217 bytes
✓ playbook_json     → negotiation_playbook.json | 1648 bytes
```

A reader holding the contract and not its fallback positions has the half of the document that says
what we want.

## What it says about itself

| Limitation | In every playbook |
| :-- | :-- |
| Fallbacks come from the bundled corpus | "not written for this engagement" |
| Negotiability is inferred from modality | "it is not a legal opinion" |
| Nobody reviewed it | "a starting position, not advice" |

## Reproducing it

```bash
python -m pytest tests/test_playbook.py -q
```

## What is not done

| Missing | Consequence |
| :-- | :-- |
| Playbook in the interface | only the export exists; no screen renders it |
| Playbook in the MCP tools | `draft_sow` returns a plan, not a playbook |
| Per-jurisdiction mandatory rules | negotiability is inferred from passage modality, not from a jurisdiction table |
| Approval routing | an escalation trigger names the need for sign-off, not who gives it |
| Playbook versioning | a playbook is regenerated, not tracked against negotiation rounds (#24) |
