# IPsec VPN Manager maintenance

## Shared sources
Follow docs/shared-release.md. Edit src/, root/ and po/ in this repository and use tools/export-feed.sh for packaging. Never replace an upstream app directory wholesale.

## Before each iStore submission
1. Fetch istoreos/istoreos-app-hub main and record its SHA. Start from a clean worktree at that SHA. Check the core, LuCI and meta versions independently and preserve upstream changes.
2. Run `sh tools/export-feed.sh "$TMPDIR/candidate" istore` with TMPDIR set to a private temporary directory and candidate absent. Compare the exported apps/ikev2-manager with upstream using diff -ru. Review every changed line in ikev2-manager-core/src/crypto.c and ppp-disconnect.c against upstream. Port any missing fixes back to src/ and regenerate.
3. Preserve App Hub de3ebdc9 (OpenSSL 1.1.1 EVP compatibility) and 22d0b2e9 (target Linux UAPI pidfd syscall numbers). Never assume OpenSSL 3, hardcode syscall numbers or substitute kill(pid). Require the Legacy iStore core job on the candidate commit and the regular release dry run. Record actual test scope separately from device tests.
4. Apply only reviewed changes in the App Hub worktree. From its root run `make apps-catalog`, then `make apps-diagnostics-check`. Review git status and the generated docs/app-diagnostics.jsonl diff. Include required generated updates in the submission. Investigate unrelated changes separately. If the submission tooling excludes generated files, adjust the submission patch before sending.
5. Run `git diff --cached --check`, inspect the staged diff and confirm the PR freshness check passes. Recheck after rebasing. A merged PR alone does not confirm store availability.
