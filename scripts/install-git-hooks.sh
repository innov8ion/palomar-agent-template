#!/usr/bin/env bash
set -euo pipefail

# Install a harness-agnostic local Git pre-commit hook enforcing:
# - Challenge.lean + comparator.json SHA-256 audit pin (`scripts/check-audit-pin.py`)
# - Lean source requirements (`scripts/check-lean-sources.py`)
# - No unlinked run-specific kernel claims (`scripts/lint-claims.py`)
#
# Works identically across Claude Code, OpenAI Codex, Antigravity, Gemini CLI,
# Grok/GrokBot, Cursor, or manual terminal commits.

root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
hook_dir=$(git rev-parse --git-path hooks)
mkdir -p "$hook_dir"
hook="$hook_dir/pre-commit"

cat > "$hook" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
root=$(git rev-parse --show-toplevel)
cd "$root"
python3 scripts/check-audit-pin.py
python3 scripts/check-lean-sources.py
python3 scripts/lint-claims.py
EOF

chmod +x "$hook"
echo "Installed harness-agnostic pre-commit hook at $root/$hook"
