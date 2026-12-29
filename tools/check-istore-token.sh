#!/usr/bin/env bash
# Read-only checks. Never log auth headers or token values.
set -euo pipefail
if [[ -z "${GH_TOKEN:-}" ]]; then
  echo '::error::Missing Actions secret ISTORE_PR_TOKEN. Configure it, then rerun failed jobs.'
  exit 1
fi
scopes=$(gh api -i user | awk -F': ' 'tolower($1)=="x-oauth-scopes"{gsub(/\r/,"",$2); print $2}')
if [[ "$scopes" != public_repo ]]; then
  echo '::error::Use a dedicated classic token with only public_repo scope.'
  exit 1
fi
test "$(gh api user --jq .login)" = lisiimage
gh api repos/lisiimage/istoreos-app-hub --jq '
  .permissions.push and .parent.full_name == "istoreos/istoreos-app-hub" and (.archived | not)
' | grep -qx true
gh api repos/istoreos/istoreos-app-hub/branches/main --jq .name | grep -qx main
gh api 'repos/istoreos/istoreos-app-hub/pulls?per_page=1' --silent
echo "Verified token scope, fork write permission and upstream visibility. No changes made."
