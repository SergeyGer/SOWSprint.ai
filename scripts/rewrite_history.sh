#!/usr/bin/env bash
# Rewrite the published history to remove the four attempt JSONs that carried configuration secrets (P0).
# Run from a mirror clone; see docs/security/git-history-rewrite.md. Does not force-push automatically.
set -euo pipefail
REPO_URL="${1:-https://github.com/SergeyGer/SOWSprint.ai.git}"
WORK="${2:-/tmp/sowsprint-rewrite}"
rm -rf "$WORK"
git clone --mirror "$REPO_URL" "$WORK"
cd "$WORK"
command -v git-filter-repo >/dev/null || pip install --quiet git-filter-repo
git filter-repo --force --invert-paths \
  --path docs/fin-509/attempt-1.json \
  --path docs/fin-509/attempt-2.json \
  --path docs/fin-509/phase2-attempt-1.json \
  --path docs/fin-509/phase2-attempt-2.json
echo "verify: git log --all -S auth_users -- . (must print nothing)"
if git log --all -S auth_users -- . | grep -q .; then echo "FAILED: auth_users still in history"; exit 1; fi
echo "rewrite complete in $WORK; push with: git push --force --all && git push --force --tags"
