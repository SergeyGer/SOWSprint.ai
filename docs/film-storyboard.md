# Product film: script and shot list (FIN-509)

60–90 seconds, English narration, recorded from the approved release candidate with a reproducible demo
fixture. **Synthetic data only.**

---

## What this film is, and is not

It is a concise product film about the problem and the evidence, not a tour of the implementation. It
shows **what the product does with synthetic material**, and it says so on screen.

It is **not** a claim that any feature is legally validated. Every figure it shows is computed from the
checked-in sample, and the deck says which sample.

**Narration is synthesised** (`espeak-ng`) — there is no human voice in this recording, and the film must
not imply one.

---

## Shot list

| Time | Picture | Narration |
| :-- | :-- | :-- |
| 00–05 | Title card: “Contract reviews are slow. AI can miss critical exceptions.” SOWSprint.ai as brand | “Contract reviews are slow, and an AI that reads fast can still miss the exception that matters.” |
| 05–15 | Live app, adapter table visible: `Reasoning — deterministic offline engine`, `Vector store — 615 chunks indexed` | “SOWSprint drafts a statement of work and audits an existing contract — and says which engine answered.” |
| 15–30 | Audit journey: claim checked against the customer's own retention policy. Highlight **contradicted** | “Here the contract says twenty-four months. The policy says twelve. That is a contradiction, and it is shown with the sentence it contradicts.” |
| 30–40 | Highlight **missing evidence** | “And here the claim has no source at all — which is not the same as being wrong, and the product does not pretend otherwise.” |
| 40–55 | Review export: evidence, limitations, reviewer disclosure | “Every result carries its evidence, its limitations and the fact that one reviewer — not two — produced these labels.” |
| 55–70 | Timeline and playbook: clause history across rounds, fallback positions | “A clause's history across negotiation rounds, and the fallback position with its citation.” |
| 70–80 | Closing card: measured limitations | “Measured on 240 frozen claims: verdict macro-F1 0.71. Two of six classes still at zero recall. The numbers are published with the release, not in a footnote.” |
| 80–90 | End card: repository and demo URL | “SOWSprint.ai — the evidence, and where it stops.” |

---

## Production requirements

| Requirement | Value |
| :-- | :-- |
| Resolution, aspect, frame rate | 1920×1080, 16:9, 30 fps |
| Codec | MP4 H.264 / AAC, fast-start for web streaming |
| Loudness | −16 ± 2 LUFS integrated, peak ≤ −1 dBTP |
| Subtitles | separate English SRT, no burned-in text unless unavoidable |
| Voice | `espeak-ng` synthesis, stated in the description |
| Data | synthetic only; no customer corpus, no keys |

Acceptance is measured by `scripts/video_qc.py`, which checks the numbers above and fails loudly — the
earlier cut measured −25.1 LUFS against a −16 target and carried no subtitle track, and nobody noticed
because it “sounded fine on a laptop”.

---

## Recording chain (both machines)

| Step | Machine |
| :-- | :-- |
| Live application | **NUC** (Chainlit), reachable over the tunnel at `127.0.0.1:2224` |
| Browser capture (`record_demo.py`, Playwright) | **VPS** |
| Narration (`espeak-ng`) | **VPS** |
| Assembly, loudness, subtitles (`ffmpeg`) | **VPS** |
| Acceptance (`video_qc.py`) | **VPS** |

A test frame from the live application has been captured (1920×1080, adapter table and corpus line
visible), so the capture path is confirmed before recording begins.

---

## Honest status

| Done | Not done |
| :-- | :-- |
| Script and shot list | Recording of the scenes |
| Capture path proven with a real frame | Narration track |
| Acceptance script exists and documents a past failure it catches | Assembly, loudness measurement, SRT |
| — | Owner approval of the cut |

**FIN-509 is not complete.** A storyboard is the first artefact, not the film.
