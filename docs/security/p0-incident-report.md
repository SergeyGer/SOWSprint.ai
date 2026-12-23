# P0 incident report — configuration secrets in published attempt metadata

Status: **draft for owner review** (agent-prepared; owner sign-off pending). No secret values are reproduced here.

## What happened

The attempt-metadata recorder wrote a filtered settings dump to `docs/fin-509/attempt-1.json`, `attempt-2.json`,
`phase2-attempt-1.json` and `phase2-attempt-2.json`. The filter excluded keys containing `key`, `token`, `secret`,
`password` or `url`, but not `auth_users`, `jira_email` or `notion_parent_page_id`. Those four public JSON files
therefore contained auth user records with password hashes, the Jira account email and the Notion parent page id.
The files were published by PRs #312, #319, #368 and #369 and removed from the current tree by #370. Only these three fields were exposed; provider API keys and tokens were filtered out by the recorder and were not in the published files. The owner checklist marks provider-key rotation as precautionary and auth_user hashes / Jira email / Notion parent page id as exposed.

## Impact

- scrypt password hashes and usernames for local app auth users; API-key hashes were not in the dump;
- Jira account email and Notion parent page id (identifiers of external systems);
- provider API keys were not present in the published files (the filter matched `key`/`token`/`secret`);
- no evidence of misuse; exposure window from first publication (PR #312, 2026-12-18) to scrub (#370, 2026-12-20).

## Containment

1. Scrubbed the four JSON files; restricted config export to an explicit allow-list with a forbidden-key guard
   (`sowsprint.security.publish.public_config`), test added.
2. Added `scripts/check_public_artifacts.py` scanning tracked public docs for forbidden keys and hash/key patterns;
   runs clean on `main`.
3. Rewrote Git history with owner approval: removed the four files from every commit, force-pushed with the
   `Protect Main` ruleset temporarily disabled and restored; local clone synced; verified no leaked attempt JSONs and
   no `password_hash` JSON values in rewritten history; backup of the old history kept only in `/tmp`.
4. Reconciled the Phase 3 report/metadata with the actual integration mode; added the mandatory experiment dry-run
   guard (`--experiment`, `require_dry_run`).
5. Included the six attached revision-lineage regression tests and the 14 replay controls in CI.

## Residual risk and open actions

- GitHub keeps old objects reachable through `refs/pull/*` and caches until Support purges them (owner action).
- Credentials exposed in the dump must be rotated by the owner; see
  [phase5.1-owner-action-checklist.md](../fin-509/phase5.1-owner-action-checklist.md).
- The old Dependabot PRs must be recreated after the rewrite.

## Lessons

- Export only through an explicit allow-list; never a denylist.
- Scan public artifacts in CI, including JSON config dumps.
- Treat `auth_users` and external-system identifiers as secrets in every report.
