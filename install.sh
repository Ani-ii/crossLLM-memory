#!/usr/bin/env bash
# crossLLM-memory installer
#
#   curl -fsSL https://raw.githubusercontent.com/Ani-ii/crossLLM-memory/main/install.sh | bash
#   curl -fsSL https://raw.githubusercontent.com/Ani-ii/crossLLM-memory/main/install.sh | bash -s -- myapp ~/code/myapp
#
# Installs (or updates) the server in $CROSSLLM_DIR (default ~/crossLLM-memory) with its own
# Python venv. With <name> <folder-or-git-url> it also registers that project in every CLI found
# (Claude Code, Gemini CLI, Codex CLI). Nothing outside that folder and the CLIs' MCP configs is changed.
set -euo pipefail

REPO="${CROSSLLM_REPO:-https://github.com/Ani-ii/crossLLM-memory.git}"
DIR="${CROSSLLM_DIR:-$HOME/crossLLM-memory}"

say() { printf '\033[1;32m==>\033[0m %s\n' "$*"; }
die() { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }

command -v git >/dev/null || die "git is required"
PY=$(command -v python3 || true)
[ -n "$PY" ] || die "python3 (3.10+) is required"
"$PY" -c 'import sys; sys.exit(sys.version_info < (3, 10))' || die "python 3.10+ is required (found $("$PY" -V))"

if [ -d "$DIR/.git" ]; then
  say "Updating $DIR"
  git -C "$DIR" pull --ff-only -q
else
  say "Cloning into $DIR"
  git clone -q "$REPO" "$DIR"
fi

say "Setting up Python environment"
[ -x "$DIR/.venv/bin/python" ] || "$PY" -m venv "$DIR/.venv"
"$DIR/.venv/bin/python" -m pip install -q --upgrade pip
"$DIR/.venv/bin/python" -m pip install -q -r "$DIR/requirements.txt"
chmod +x "$DIR/add-project.sh"

FOUND=""
for c in claude gemini codex; do command -v "$c" >/dev/null && FOUND="$FOUND $c"; done
say "CLIs found:${FOUND:- none}"

if [ $# -ge 2 ]; then
  "$DIR/add-project.sh" "$1" "$2"
else
  echo
  echo "Installed. Add a project with:"
  echo "  $DIR/add-project.sh <name> <folder-or-git-url>"
fi
