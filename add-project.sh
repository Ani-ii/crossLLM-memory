#!/usr/bin/env bash
# Register a project with the context MCP server in Claude Code, Gemini CLI and Codex CLI.
#
#   add-project.sh <name> <folder-or-git-url>
#
#   add-project.sh myapp ~/code/myapp
#   add-project.sh myapp https://github.com/you/myapp.git   (cloned to ~/myapp)
#
# Registers in whichever of Claude Code / Gemini CLI / Codex CLI are installed.
# Then ask Claude, Gemini or Codex: "how is myapp doing?"
# Remove: claude mcp remove myapp-context -s user; gemini mcp remove -s user myapp-context; codex mcp remove myapp-context
set -euo pipefail

has() { command -v "$1" >/dev/null; }
has claude || has gemini || has codex || { echo "No supported CLI found (claude, gemini, codex)."; exit 1; }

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
has claude && claude mcp add --scope user "$NAME-context" -- "$PY" "$SERVER" "$DIR" --stdio
has gemini && gemini mcp add -s user --description "$NAME project context" "$NAME-context" "$PY" "$SERVER" "$DIR" --stdio
if has codex; then
  codex mcp add "$NAME-context" -- "$PY" "$SERVER" "$DIR" --stdio
  # Codex: pre-approve the read-only tools (add_decision / log_session still ask first)
  CODEX_CFG="${CODEX_HOME:-$HOME/.codex}/config.toml"
  for t in get_project_brief search read_file fetch list_files get_decisions get_sessions git_log git_diff; do
    grep -qF "[mcp_servers.$NAME-context.tools.$t]" "$CODEX_CFG" ||
      printf '\n[mcp_servers.%s.tools.%s]\napproval_mode = "approve"\n' "$NAME-context" "$t" >> "$CODEX_CFG"
  done
fi

echo
echo "Done. Start a new chat in Claude Code, Codex, or Gemini (from a trusted folder), and ask: how is $NAME doing?"
