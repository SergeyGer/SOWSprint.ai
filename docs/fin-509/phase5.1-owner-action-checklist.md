# Phase 5.1 — owner action checklist (remaining P0 security items)

Everything below requires owner or GitHub administrator access and was **not** performed by the agent. The current
tree and history are clean; the six attached Phase 5.1 controls and the 14 replay controls pass. Budget untouched
($17.23 remaining); no live call was made.

## 1. Rotate the credentials exposed in the published configuration dump

The four pre-rewrite attempt JSON files under `docs/fin-509/` carried a settings dump with **`auth_users` (password
hashes), `jira_email` and `notion_parent_page_id` only**. Provider API keys and tokens were **not** in the published
files: the recorder filtered keys containing `key`, `token`, `secret`, `password` or `url`. Rotation of the provider
keys below is precautionary hygiene (the keys existed in the same settings object), not a confirmed exposure; the
values known to be exposed are the auth-user hashes, the Jira account email and the Notion parent page id.

| Secret | Exposure status | Where to rotate | Done |
|---|---|---|
| `SOWSPRINT_OPENAI_API_KEY` | not in published JSON (precautionary) | OpenAI dashboard | [ ] |
| `SOWSPRINT_ANTHROPIC_API_KEY` | not in published JSON (precautionary) | Anthropic console | [ ] |
| `SOWSPRINT_GROQ_API_KEY` | not in published JSON (precautionary) | Groq console | [ ] |
| `SOWSPRINT_GEMINI_API_KEY` | not in published JSON (precautionary) | Google AI Studio | [ ] |
| `SOWSPRINT_COHERE_API_KEY` | not in published JSON (precautionary) | Cohere dashboard | [ ] |
| `SOWSPRINT_QDRANT_API_KEY` | not in published JSON (precautionary) | Qdrant Cloud | [ ] |
| `SOWSPRINT_WHISPER_API_KEY` | not in published JSON (precautionary) | provider console | [ ] |
| `SOWSPRINT_JIRA_API_TOKEN` (+ `jira_email`) | **jira_email exposed**; token not in JSON (precautionary) | Atlassian API tokens; verify the account email | [ ] |
| `SOWSPRINT_NOTION_API_KEY` (+ `notion_parent_page_id`) | **parent page id exposed**; API key not in JSON (precautionary) | Notion integrations; verify the parent page id | [ ] |
| `SOWSPRINT_AUTH_USERS` local password hashes | **exposed** | replace with new hashes; force re-login | [ ] |
| `SOWSPRINT_AUTH_API_KEYS` local API keys | not in published JSON (precautionary) | revoke and reissue | [ ] |

After rotation: restart the app, invalidate sessions, update `.env` (never commit it), and confirm no old key is used
by checking provider audit logs. The local rotation helper can generate new `auth_users`/`auth_api_keys` hashes and
write the new secrets only to `.internal/` (not tracked); the agent can run it on request without printing values.

## 2. GitHub Support — purge old objects and caches after the history rewrite

History rewrite completed on 2026-12-21 (`main` = `8b08e8d`, verified: 0 leaked attempt JSONs in rewritten history,
0 JSON `password_hash` values, 0 leak markers via `scripts/check_public_artifacts.py`). GitHub still keeps old blobs
reachable through `refs/pull/*` and cached views. Send a request to GitHub Support with:

- repository: `SergeyGer/SOWSprint.ai`;
- request: purge old `refs/pull/*` objects, unreachable/cached objects and views from the four pre-rewrite files
  `docs/fin-509/attempt-1.json`, `attempt-2.json`, `phase2-attempt-1.json`, `phase2-attempt-2.json` (rewrite date
  2026-12-21);
- confirmation: reply from Support, then re-run `git log --all -S 'auth_users'` and `scripts/check_public_artifacts.py`.
- [ ] Request sent · [ ] Support confirmation received · [ ] Post-purge verification

## 3. Dependabot PRs after the rewrite

Four open Dependabot PRs (#330, #202, #201, #200) were opened against the pre-rewrite base. Close the stale ones and
let Dependabot recreate them against the rewritten `main`; confirm `Protect Main` ruleset is active and CI is green.
- [ ] Stale PRs closed · [ ] Recreated/merged · [ ] Ruleset active

## 4. Incident report

Write the incident report with the sections below (owner owns the final sign-off; agent can draft it on request):
- what leaked: names of fields and file paths, not values; how long it was public; how it was found;
- impact assessment: password hashes (scrypt), auth user records, Jira email, Notion parent page id;
- containment: scrub, allow-list export, CI scan, history rewrite, dry-run guard;
- eradication/rotation status (section 1), residual risk (PR refs/cache until purge);
- lessons: publish through an explicit allow-list, scan public artifacts in CI, never export raw settings.
- [ ] Draft reviewed · [ ] Signed off

## 5. Independent Workspace tasks

#299 (SOW wizard), #300 (Export Centre / Reference Library), #301 (shell/manager screens), #302 (reproducible
scenario), #271 (wiki/README remainder): open; no claim of completion in this cycle — they continue in parallel.
No live generation, publication or provisioning is authorised; Film V3 stays blocked; thresholds, critic rules and
the independent verifier FAIL 0.643 are unchanged.
