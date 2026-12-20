# Git history rewrite — plan and procedure (P0, owner-approved)

Owner decision: **rewrite history** to remove the configuration secrets that were committed in
`docs/fin-509/attempt-1.json`, `attempt-2.json`, `phase2-attempt-1.json` and `phase2-attempt-2.json`.

## What is in history

The four JSON files carried a settings dump with `auth_users` (password hashes), `jira_email` and
`notion_parent_page_id`. They were first added by PR #312 (`7168a11` / merge `e277063`) and modified by
PR #319, #368, #369; PR #370 (`b77d811`) scrubbed the current tree, but the old blobs remain reachable from history.
Commits touching the files:

`7168a11`, `e277063`, `e7bc0b2`, `c0481b7`, `fb5727b`, `3d450cf`, `22f2092`, `39794a1`, `5fe48cf`, `b77d811`

(plus the corresponding PR head refs on GitHub, which keep the old objects alive even after a branch rewrite).

## Procedure

1. Make a mirror clone (never rewrite in the working checkout):
   `git clone --mirror https://github.com/SergeyGer/SOWSprint.ai.git sowsprint-rewrite.git`
2. Install `git-filter-repo` (`pip install git-filter-repo`).
3. Remove the four files from every commit:
   `git filter-repo --force --invert-paths --path docs/fin-509/attempt-1.json --path docs/fin-509/attempt-2.json --path docs/fin-509/phase2-attempt-1.json --path docs/fin-509/phase2-attempt-2.json`
4. Re-add the **scrubbed** current versions as one ordinary commit after the rewrite (they are valid attempt
   metadata without secrets).
5. Verify: `git log --all -S auth_users -- .` prints nothing; `git grep auth_users $(git rev-list --all)` empty;
   run `scripts/check_public_artifacts.py`.
6. Force-push every rewritten ref (`git push --force --all`, `--tags`), then on GitHub ask the owner/administrator to
   allow the force-push past the "Protect Main" ruleset for this operation if it is refused.
7. Post-rewrite: every clone must be re-cloned or reset; open PRs must be rebased or recreated; release tags and
   the wiki need the same treatment; branch protection/ruleset unchanged.
8. Ask GitHub Support to purge cached views and the `refs/pull/*` objects that still reference the old blobs;
   until that purge, treat the leaked values as exposed — rotate the affected credentials (owner is doing this
   separately).

## Verification checklist

- [ ] `auth_users`, `jira_email`, `notion_parent_page_id` absent from every commit and from `git rev-list --all` grep.
- [ ] `scripts/check_public_artifacts.py` passes on the rewritten checkout.
- [ ] Full test suite and CI green on the rewritten `main`.
- [ ] Old PR refs purged or acknowledged as residual; credentials rotated.

## Residual risks

* Force-pushing `main` rewrites SHAs used in PRs, issues, reports and external links; existing clones become
  divergent and must be re-cloned.
* GitHub keeps old objects reachable through PR refs and caches until Support purges them; a rewrite alone does
  not guarantee deletion everywhere.
* Until rotation is complete, the leaked password hashes and external identifiers must be treated as compromised.
