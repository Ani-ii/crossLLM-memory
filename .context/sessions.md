

### 2026-12-08 16:45 - Claude (Claude Code)
Built and published crossLLM-memory (this repo, github.com/Ani-ii/crossLLM-memory): one MCP server giving Claude Code, Gemini CLI and Codex CLI the same project memory (rules file, DECISIONS.md, .context/sessions.md). All three were tested on a real project (stonks); each fetched get_project_brief on its own from a plain "how is stonks doing?". Work this session:
- Codex CLI support. codex exec cannot ask for approval, so add-project.sh pre-approves the 9 read-only tools via [mcp_servers.<name>.tools.<tool>] approval_mode="approve" in ~/.codex/config.toml. add_decision and log_session still ask first.
- Gemini CLI: Google OAuth login never stuck, so it uses an AI Studio API key (separate project). The default model was overloaded and 2.5 models are closed to new users, so it uses gemini-3.5-flash-lite. In headless -p mode MCP tools are hidden unless pre-approved with --allowed-tools.
- Server: blocked paths (.env, ../) now raise ToolError with a clear reason instead of crashing. Added selftest.py.
- README: best-use-case section (keep working across LLMs and accounts when a usage limit is hit; save before the limit), generic myapp/blog examples, 4 screenshots rendered as SVG from real terminal output.
- Diagram: briefly split rules/decisions/diary with AGENTS.md preferred, then reverted at the user's request. It now shows "CLAUDE.md / AGENTS.md", with a note that the rules file is written once at setup and sessions.md is what every LLM updates.
- Registered this repo itself as a project: crossllm-context.

**Next:** Plan from the user: 1) Make the repo private, then post about it on LinkedIn. 2) Turn it into a connector that people can download/install on their laptop. 3) Make the repo public again once the website gets views. Open ideas: a one-line installer for the connector; Option C (HTTPS server) for browser LLMs is deferred.


### 2026-12-08 17:09 - Claude (Claude Code)
Packaging and docs session. Added install.sh, a one-line installer and updater (curl ... install.sh | bash [-s -- name path]): it checks git and Python 3.10+, clones to ~/crossLLM-memory (CROSSLLM_DIR to override), creates a venv, and registers projects. Tested: fresh install, rerun-update, selftest. add-project.sh now registers in whichever of claude/gemini/codex are installed instead of failing when one is missing. Added the MIT license (Anish Choudhary). The repo is public; the raw install URL returns 200. README: one-line install section (manual install in a collapsible block), and a Benefits section (fewer tokens via the compact brief vs a huge DECISIONS.md, consistent write-back format, no per-tool setup, any project from anywhere, hand-off across LLMs and accounts, partial secret blocking, optional browser mode). Browser mode is documented as read + notes only, no code edits. How it works, as explained to the user: each CLI's config lists <name>-context -> server.py <path>; the CLI launches one passive stdio process per project each session. The LLM learns the tools from their names and descriptions, plus a standing instruction to call get_project_brief first, but chooses its tools freely. Code editing is done by the CLI's own tools. The server stores only DECISIONS.md and .context/sessions.md, and reads everything else live.

**Next:** User plan: LinkedIn post with the one-line installer. Possible v2: package for PyPI so `uvx crossllm-memory add <name> <path>` works without cloning. Option C (HTTPS server for browser LLMs) is still deferred.
