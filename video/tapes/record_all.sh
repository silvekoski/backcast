#!/usr/bin/env bash
# Records the terminal takes in video/tapes/ to video/public/rec/term-<name>.mp4 with VHS (spec 15.3).
# Usage: bash video/tapes/record_all.sh [names...]     default: banner detect factory backtest budget mcp
# Needs: vhs and ttyd, JetBrains Mono in fontconfig, the CLI in the repo .venv (uv sync), claude for the mcp take.
# BACKCAST_MCP sets the MCP server command (default: "python -m backcast.mcp_server", the command in docs/INTEGRATION.md).
set -uo pipefail
cd "$(dirname "$0")"
REPO=$(cd ../.. && pwd)
export BACKCAST_REPO=$REPO
mkdir -p ../public/rec
fc-list : family | grep -qx "JetBrains Mono" || { echo "JetBrains Mono is not installed (~/.local/share/fonts, then fc-cache -f)"; exit 1; }

# The theme comes from brand/vhs-theme.json, so the takes and the brand cannot drift apart.
printf 'Set Theme %s\n' "$(python3 -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1]))))' "$REPO/brand/vhs-theme.json")" > _theme.tape

# The MCP take runs Claude Code in a neutral folder. The repo path lives only in this file, not on screen.
mkdir -p /tmp/backcast-demo
read -ra MCP <<< "${BACKCAST_MCP:-python -m backcast.mcp_server}"
python3 - "$REPO" "${MCP[@]}" > /tmp/backcast-demo/mcp.json <<'PY'
import json, sys
repo, cmd = sys.argv[1], sys.argv[2:]
print(json.dumps({"mcpServers": {"backcast": {"command": "uv", "args": ["run", "--project", repo, *cmd]}}}))
PY

ok() { (cd "$REPO" && "$@" >/dev/null 2>&1); }
names=("$@"); [ ${#names[@]} -eq 0 ] && names=(banner detect factory backtest budget mcp)
for n in "${names[@]}"; do
  case $n in
    mcp) ok uv run python -c "import backcast.mcp_server" || { echo "skip mcp: no MCP server yet"; continue; } ;;
    _check) ;;
    *) ok .venv/bin/backcast --help || { echo "skip $n: the backcast CLI does not run yet"; continue; } ;;
  esac
  echo "== $n"
  if vhs "$n.tape" >/tmp/backcast-vhs-$n.log 2>&1; then
    echo "   ../public/rec/term-$n.mp4 $(ffprobe -v error -show_entries format=duration -of csv=p=0 ../public/rec/term-$n.mp4 2>/dev/null) s"
  else
    echo "!! $n failed, see /tmp/backcast-vhs-$n.log"
  fi
done
