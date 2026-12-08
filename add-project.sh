#!/usr/bin/env bash
# Register a project with the context MCP server in Claude Code, Gemini CLI and Codex CLI.
#
#   add-project.sh <name> <folder-or-git-url>
#
#   add-project.sh myapp ~/code/myapp
#   add-project.sh myapp https://github.com/you/myapp.git   (cloned to ~/myapp)
#
# Then ask Claude or Gemini: "how is myapp doing?"
# Remove: claude mcp remove myapp-context -s user; gemini mcp remove -s user myapp-context; codex mcp remove myapp-context
set -euo pipefail

for c in claude gemini codex; do command -v $c >/dev/null || { echo "missing: $c"; exit 1; }; done

[ $# -eq 2 ] || { sed -n 4,7p "$0"; exit 1; }
NAME=$1; SRC=$2
HERE=$(cd "$(dirname "$0")" && pwd)
PY="$HERE/.venv/bin/python"; SERVER="$HERE/server.py"

case "$SRC" in
  http*://*|git@*)
    DIR="$HOME/$NAME"
    if [ -d "$DIR/.git" ]; then echo "Already cloned: $DIR"; else git clone "$SRC" "$DIR"; fi ;;
  *)
    DIR=$(cd "$SRC" && pwd) ;;
esac

echo "Project: $NAME -> $DIR"
claude mcp add --scope user "$NAME-context" -- "$PY" "$SERVER" "$DIR" --stdio
gemini mcp add -s user --description "$NAME project context" "$NAME-context" "$PY" "$SERVER" "$DIR" --stdio
codex mcp add "$NAME-context" -- "$PY" "$SERVER" "$DIR" --stdio
# Codex: pre-approve the read-only tools (add_decision / log_session still ask first)
CODEX_CFG="${CODEX_HOME:-$HOME/.codex}/config.toml"
for t in get_project_brief search read_file fetch list_files get_decisions get_sessions git_log git_diff; do
  grep -qF "[mcp_servers.$NAME-context.tools.$t]" "$CODEX_CFG" ||
    printf '\n[mcp_servers.%s.tools.%s]\napproval_mode = "approve"\n' "$NAME-context" "$t" >> "$CODEX_CFG"
done

echo
echo "Done. Start a new chat in Claude Code, Codex, or Gemini (from ~/llm-work), and ask: how is $NAME doing?"
