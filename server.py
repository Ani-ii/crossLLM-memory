"""
project-context MCP server
--------------------------
Lets any MCP-capable LLM (Claude, ChatGPT, Gemini, Cursor, Claude Code...) pull
context about ONE project on demand instead of you pasting files.

Safety model:
  * Read-only access to files inside PROJECT_ROOT only (no path escapes, symlinks resolved).
  * Secret-looking files (.env, keys, credentials...) are never listed, read or searched.
  * The only writes: append to the decisions file and to .context/sessions.md.
  * HTTP endpoint lives under a long random secret path: /<SECRET>/mcp
    (browser connectors can't send custom auth headers, so the URL itself is the password).

Usage:
  .venv/bin/python server.py /path/to/your/project            # http on 127.0.0.1:8765
  .venv/bin/python server.py /path/to/your/project --stdio    # for Claude Code / Desktop (local, no network)
"""

from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings

# ----------------------------------------------------------------- config ---

SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "env", "__pycache__", ".mypy_cache",
    ".pytest_cache", ".ruff_cache", "dist", "build", ".next", ".idea", ".vscode",
    ".tox", ".cache", "target",
}
# Never list / read / search these (matched against file name and relative path).
DENY_PATTERNS = [
    ".env", ".env.*", "*.env", "*.pem", "*.key", "*.p12", "*.pfx", "*.keystore",
    "id_rsa*", "id_ed25519*", "id_ecdsa*", "*.kdbx", ".netrc", ".npmrc", ".pypirc",
    "*secret*", "*credential*", "*token*", "*password*", "*.sqlite", "*.db",
    ".git-credentials", "service-account*.json", ".mcp-secret",
]
MAX_FILE_BYTES = 1_000_000      # don't touch files bigger than 1 MB
MAX_READ_LINES = 400            # max lines returned by one read_file call
DECISION_FILE_NAMES = ["decision.md", "decisions.md", "DECISION.md", "DECISIONS.md", "docs/decisions.md"]
INSTRUCTION_FILE_NAMES = ["CLAUDE.md", "AGENTS.md", "GEMINI.md", ".cursorrules", "README.md"]
SESSIONS_FILE = ".context/sessions.md"

ROOT: Path = Path(".").resolve()   # set in main()

INSTRUCTIONS = """\
You are connected to the user's project through this server. Do NOT ask the user to paste files.
1. ALWAYS call get_project_brief first, before answering anything about the project.
2. Fetch more only when needed: search -> read_file (use line ranges), list_files, get_decisions, git_log.
3. Respect existing decisions in the decisions file; don't silently contradict them.
4. When the user and you settle something important, call add_decision.
5. Before the conversation ends (or when the user says 'save'), call log_session with a short summary
   so the next LLM can continue where you left off.
"""

mcp = MCPServer("project-context", instructions=INSTRUCTIONS)

# ---------------------------------------------------------------- helpers ---


def _is_denied(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1].lower()
    rel_l = rel.lower()
    return any(fnmatch.fnmatch(name, p) or fnmatch.fnmatch(rel_l, p) for p in DENY_PATTERNS)


def _safe_path(rel: str) -> Path:
    """Resolve a user/LLM supplied path and make sure it stays inside ROOT and isn't secret."""
    rel = (rel or ".").strip().lstrip("/")
    p = (ROOT / rel).resolve()
    if p != ROOT and ROOT not in p.parents:
        raise ToolError("Path is outside the project.")
    r = p.relative_to(ROOT).as_posix() if p != ROOT else "."
    if any(part in SKIP_DIRS for part in Path(r).parts) or _is_denied(r):
        raise ToolError(f"Access to '{r}' is blocked.")
    return p


def _rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def _walk_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".") or d == ".context")
        for f in sorted(filenames):
            p = Path(dirpath) / f
            if p.is_symlink():
                continue
            rel = _rel(p)
            if not _is_denied(rel):
                yield p


def _read_text(p: Path) -> str | None:
    try:
        if p.stat().st_size > MAX_FILE_BYTES:
            return None
        data = p.read_bytes()
    except OSError:
        return None
    if b"\x00" in data[:4096]:      # binary
        return None
    return data.decode("utf-8", errors="replace")


def _find_first(names: list[str]) -> Path | None:
    for n in names:
        p = ROOT / n
        if p.is_file():
            return p
    return None


def _git(*args: str) -> str:
    try:
        out = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"(git failed: {e})"
    return (out.stdout or out.stderr).strip() or "(no output)"


def _truncate(s: str, n: int) -> str:
    return s if len(s) <= n else s[:n] + f"\n... [truncated, {len(s) - n} more chars - use read_file for the rest]"


def _now() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


# ------------------------------------------------------------------ tools ---


@mcp.tool()
def get_project_brief() -> str:
    """ALWAYS CALL THIS FIRST. Returns the project's instruction file (CLAUDE.md/AGENTS.md/README),
    the latest decisions, the last sessions' summaries, a shallow file tree and recent git commits."""
    parts = [f"# Project: {ROOT.name}\n(root: {ROOT})"]

    instr = _find_first(INSTRUCTION_FILE_NAMES)
    if instr:
        parts.append(f"## {_rel(instr)}\n" + _truncate(_read_text(instr) or "", 8000))

    dec = _find_first(DECISION_FILE_NAMES)
    if dec:
        text = _read_text(dec) or ""
        parts.append(f"## Latest decisions (tail of {_rel(dec)}; call get_decisions for more)\n" + text[-3000:])

    sess = ROOT / SESSIONS_FILE
    if sess.is_file():
        parts.append("## Recent sessions (most recent last)\n" + (_read_text(sess) or "")[-2500:])

    parts.append("## Files (depth 2)\n" + list_files(".", depth=2))
    if (ROOT / ".git").exists():
        parts.append("## Recent commits\n" + _git("log", "--oneline", "-n", "10"))
        parts.append("## Uncommitted changes\n" + _git("status", "--short"))
    return "\n\n".join(parts)


@mcp.tool()
def list_files(directory: str = ".", depth: int = 3) -> str:
    """List project files under `directory` (relative to project root) up to `depth` levels."""
    base = _safe_path(directory)
    if not base.is_dir():
        return f"'{directory}' is not a directory."
    depth = max(1, min(depth, 8))
    lines: list[str] = []
    base_depth = len(base.relative_to(ROOT).parts) if base != ROOT else 0
    for p in _walk_files():
        if base != ROOT and base not in p.parents:
            continue
        d = len(p.relative_to(ROOT).parts) - base_depth
        if d <= depth:
            lines.append(_rel(p))
        if len(lines) >= 500:
            lines.append("... (more files; narrow `directory`)")
            break
    return "\n".join(lines) or "(empty)"


@mcp.tool()
def read_file(path: str, start_line: int = 1, end_line: int = 0) -> str:
    """Read a project file (relative path). Use start_line/end_line (1-based, inclusive) for big files.
    end_line=0 means 'to the end' (capped at 400 lines per call)."""
    p = _safe_path(path)
    if not p.is_file():
        return f"File not found: {path}"
    text = _read_text(p)
    if text is None:
        return f"'{path}' is binary or larger than {MAX_FILE_BYTES} bytes."
    lines = text.splitlines()
    total = len(lines)
    start = max(1, start_line)
    end = total if end_line <= 0 else min(end_line, total)
    end = min(end, start + MAX_READ_LINES - 1)
    body = "\n".join(f"{i:>5}| {lines[i - 1]}" for i in range(start, end + 1))
    more = f"\n... ({total - end} more lines; call again with start_line={end + 1})" if end < total else ""
    return f"{_rel(p)} (lines {start}-{end} of {total})\n{body}{more}"


@mcp.tool()
def search(query: str, file_glob: str = "*", max_results: int = 40) -> str:
    """Case-insensitive text search across project files. Returns 'path:line: snippet'.
    file_glob filters file names, e.g. '*.py' or '*.md'. Prefer this over reading whole files."""
    if not query.strip():
        return "Empty query."
    rx = re.compile(re.escape(query), re.IGNORECASE)
    max_results = max(1, min(max_results, 200))
    hits: list[str] = []
    for p in _walk_files():
        if not fnmatch.fnmatch(p.name, file_glob):
            continue
        text = _read_text(p)
        if not text:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if rx.search(line):
                hits.append(f"{_rel(p)}:{i}: {line.strip()[:200]}")
                if len(hits) >= max_results:
                    return "\n".join(hits) + "\n... (limit reached; refine query or file_glob)"
    return "\n".join(hits) or "No matches."


@mcp.tool()
def fetch(id: str) -> str:
    """Fetch a whole file by its relative path (alias for read_file, for ChatGPT-style connectors)."""
    return read_file(id)


@mcp.tool()
def get_decisions(topic: str = "") -> str:
    """Return the decisions file. If `topic` is given, only sections/lines mentioning it."""
    dec = _find_first(DECISION_FILE_NAMES)
    if not dec:
        return "No decisions file yet (add_decision will create decision.md)."
    text = _read_text(dec) or ""
    if not topic:
        return _truncate(text, 20000)
    sections = re.split(r"(?m)^(?=#{1,3} )", text)
    hits = [s.strip() for s in sections if topic.lower() in s.lower()]
    return "\n\n".join(hits) or f"No decisions mention '{topic}'."


@mcp.tool()
def add_decision(title: str, decision: str, reason: str = "", made_by: str = "") -> str:
    """Append a decision to the project's decisions file. Use when something important is settled.
    made_by: which LLM/person, e.g. 'ChatGPT', 'Claude', 'Gemini', 'me'."""
    dec = _find_first(DECISION_FILE_NAMES) or (ROOT / "decision.md")
    entry = f"\n\n## {title.strip()}  ({_now()}{', ' + made_by if made_by else ''})\n{decision.strip()}\n"
    if reason.strip():
        entry += f"\n**Why:** {reason.strip()}\n"
    with dec.open("a", encoding="utf-8") as f:
        f.write(entry)
    return f"Decision appended to {_rel(dec)}."


@mcp.tool()
def log_session(summary: str, llm: str = "", next_steps: str = "") -> str:
    """Save a short summary of this conversation so the next LLM/session can continue.
    Call at the end of a session or when the user says 'save'."""
    p = ROOT / SESSIONS_FILE
    p.parent.mkdir(exist_ok=True)
    entry = f"\n\n### {_now()}{' - ' + llm if llm else ''}\n{summary.strip()}\n"
    if next_steps.strip():
        entry += f"\n**Next:** {next_steps.strip()}\n"
    with p.open("a", encoding="utf-8") as f:
        f.write(entry)
    return "Session logged."


@mcp.tool()
def get_sessions(last_n: int = 5) -> str:
    """Return the last N session summaries written by log_session."""
    p = ROOT / SESSIONS_FILE
    if not p.is_file():
        return "No sessions logged yet."
    entries = re.split(r"(?m)^(?=### )", _read_text(p) or "")
    return "\n".join(e.strip() for e in entries[-max(1, last_n):] if e.strip())


@mcp.tool()
def git_log(n: int = 20) -> str:
    """Recent git commits (one line each) and uncommitted file changes."""
    if not (ROOT / ".git").exists():
        return "Not a git repository."
    n = max(1, min(n, 200))
    return _git("log", "--oneline", "--decorate", "-n", str(n)) + "\n\n## status\n" + _git("status", "--short")


@mcp.tool()
def git_diff(path: str = "") -> str:
    """Uncommitted changes (diff). Optionally limited to one path."""
    if not (ROOT / ".git").exists():
        return "Not a git repository."
    args = ["diff", "HEAD", "--stat", "-p"]
    if path:
        args += ["--", _rel(_safe_path(path))]
    return _truncate(_git(*args), 15000)


# ------------------------------------------------------------------- main ---


def _load_secret() -> str:
    f = Path(__file__).with_name(".mcp-secret")
    if f.is_file():
        return f.read_text().strip()
    s = secrets.token_urlsafe(24)
    f.write_text(s)
    f.chmod(0o600)
    return s


def main() -> None:
    global ROOT
    ap = argparse.ArgumentParser(description="Project context MCP server")
    ap.add_argument("project", help="path to the project folder")
    ap.add_argument("--stdio", action="store_true", help="stdio transport (Claude Code / Desktop, local only)")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()

    ROOT = Path(args.project).expanduser().resolve()
    if not ROOT.is_dir():
        sys.exit(f"Not a directory: {ROOT}")

    if args.stdio:
        mcp.run("stdio")
        return

    import uvicorn

    secret = _load_secret()
    path = f"/{secret}/mcp"
    # The secret path is the auth. Host-header (DNS-rebinding) checks are disabled so tunnel
    # hostnames (cloudflared/ngrok) work; an attacker would still need the secret path.
    app = mcp.streamable_http_app(
        streamable_http_path=path,
        stateless_http=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    print(f"\nProject : {ROOT}")
    print(f"Local   : http://127.0.0.1:{args.port}{path}")
    print(f"Tunnel  : https://<your-tunnel-host>{path}")
    print("Keep this URL private - it is the password.\n", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
