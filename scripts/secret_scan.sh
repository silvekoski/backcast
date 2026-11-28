#!/usr/bin/env bash
# Secret scan before every commit and push: gitleaks on staged files and full history, plus key prefixes.
set -euo pipefail
cd "$(dirname "$0")/.."
gitleaks protect --staged --redact --no-banner
if git rev-parse HEAD >/dev/null 2>&1; then gitleaks detect --redact --no-banner --log-opts="--all"; fi
if git grep -nIE '(sk-or-v1-[0-9a-f]{20,}|sk_[0-9a-f]{30,}|hf_[A-Za-z0-9]{30,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})' -- ':!scripts/secret_scan.sh'; then
  echo "Key prefix found in tracked files. Stop." >&2; exit 1
fi
if git diff --cached --name-only | grep -E '(^|/)\.env($|\.)' | grep -v '\.env\.example$'; then
  echo ".env file staged. Stop." >&2; exit 1
fi
echo "secret scan: clean"
