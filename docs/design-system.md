# The design system and document-first navigation

UI-201 (#72).

---

## Why a design system, and why it is not cosmetic

Before this, every colour, radius and font size in the interface was written inline at the point of
use — the same `#94a3b8` and `rgba(148,163,184,0.10)` repeated in a dozen f-strings. That has three
consequences, and only the first is cosmetic:

* the same idea looks slightly different in different places, because nothing enforces agreement;
* a status colour means whatever the last author meant by it — **amber as a warning and amber as a
  brand accent are indistinguishable to a reader**;
* changing anything means finding every occurrence, and the ones you miss are invisible until
  somebody screenshots the page.

Tokens make the third a one-line change. Components make the first two impossible to express by
accident, because there is no way to write a card that is not a card.

## Tokens by role

`Palette` holds colours **by role, not by appearance**: `warning`, not `amber`; `danger`, not `red`.
A component asks for the role, so "make warnings more muted" is one edit rather than a search for a
hex code.

`status_colour()` maps a domain status to a colour role, which is why the same status looks the same
wherever it is rendered. An **unknown status is muted, not accented** — an unrecognised word should
look unrecognised, not like good news.

Spacing has four steps and radii three. More steps than that and nobody can tell them apart, which
means the scale stops constraining anything.

## Escaping is the component's job

Every component that takes text runs it through `escape()`. Chainlit renders message content as raw
HTML, so a document title is an injection point, and the place to close it is **here** rather than at
each call site.

Two deliberate exceptions: `card`'s body and `section`'s body are markup, composed from other
components. `tile`'s value is *not* — it looks like a number and is usually one, which is exactly
why it would be forgotten, so it is escaped unless `raw=True` is passed explicitly.

## Document-first navigation

The interface opened on a description of the pipeline and then a chat transcript. Every value in the
product — a Statement of Work, its version, its audit verdict, who approved it — existed only as a
message somewhere in that transcript, and finding last week's contract meant scrolling.

`docs/documents.py` opens on the **documents**. Each card carries what a reviewer needs to decide
whether to open it: title, status, jurisdiction, version, when it last moved. The conversation
remains, one level down, as the history of how a document reached its state.

### Ordering

Documents needing a person sort **first**, then by recency. Sorting by recency alone buries the one
that is blocked and has been for a week — the oldest item is the most likely to need attention,
which is exactly backwards.

### What a card deliberately omits

No cost, no token counts, no agent names. Those belong to the run, and putting them on the document
card makes the card a dashboard. A reviewer deciding *which contract* needs none of it.

### An untitled document is still identifiable

By its id, not by the word "untitled". A list of rows all saying "untitled" is a list you cannot use.

## Testing without a browser

The components are pure functions returning strings, so the tests assert the properties that matter
rather than taking screenshots:

* **escaping** — a title with `<script>` in it comes back inert, in every text component;
* **role consistency** — the two status-chip paths agree, and the card accent is the status colour;
* **determinism** — the same input produces the same string, and no component reads the clock;
* **the palette is the only place a hex lives** — a hex literal in a component drifts from the
  palette the first time the palette moves.

That last test found a real defect while being written: `tile` interpolated its value unescaped.

## What is not done

| Missing | Consequence |
| :-- | :-- |
| A light theme | the palette is tuned for a dark surface; a light theme needs a second palette and a contrast check, not a colour swap |
| Component rendering inside Chainlit's own widgets | Chainlit's `Step` and `Action` elements take text, not HTML, so those remain plain |
| Automated visual regression | INFRA-305 is the work package for that |
