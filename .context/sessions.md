

### 2026-12-08 16:45 - Claude (Claude Code)
Built and published crossLLM-memory (this repo, github.com/Ani-ii/crossLLM-memory): one MCP server giving Claude Code, Gemini CLI and Codex CLI the same project memory (rules file, DECISIONS.md, .context/sessions.md). All three were tested on a real project (stonks); each fetched get_project_brief on its own from a plain "how is stonks doing?". Work this session:
- Codex CLI support. codex exec cannot ask for approval, so add-project.sh pre-approves the 9 read-only tools via [mcp_servers.<name>.tools.<tool>] approval_mode="approve" in ~/.codex/config.toml. add_decision and log_session still ask first.
- Gemini CLI: Google OAuth login never stuck, so it uses an AI Studio API key (separate project). The default model was overloaded and 2.5 models are closed to new users, so it uses gemini-3.5-flash-lite. In headless -p mode MCP tools are hidden unless pre-approved with --allowed-tools.
- Server: blocked paths (.env, ../) now raise ToolError with a clear reason instead of crashing. Added selftest.py.
- README: best-use-case section (keep working across LLMs and accounts when a usage limit is hit; save before the limit), generic myapp/blog examples, 4 screenshots rendered as SVG from real terminal output.
- Diagram: briefly split rules/decisions/diary with AGENTS.md preferred, then reverted at the user's request. It now shows "CLAUDE.md / AGENTS.md", with a note that the rules file is written once at setup and sessions.md is what every LLM updates.
- Registered this repo itself as a project: crossllm-context.

**Next:** Plan from the user: 1) Make the repo private, then post about it on LinkedIn. 2) Turn it into a connector that people can download/install on their laptop. 3) Make the repo public again once the website gets views. Open ideas: a one-line installer for the connector; Option C (HTTPS server) for browser LLMs is deferred.
