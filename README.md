# crossLLM-memory

**One shared project memory for every AI coding CLI.**
Claude Code, Gemini CLI and Codex CLI all read the same project brief, decisions and
session notes through one small [MCP](https://modelcontextprotocol.io) server. When one
LLM stops, the next one picks up where it left off, and you never paste files into a chat.

![Three CLIs connected to the same project context](docs/img/connected.svg)

## Best use case: keep working when you hit a usage limit

Free and paid plans cap how much you can use each LLM. When you hit a session or usage limit
in the middle of a task:

1. Say **"save"**. The current LLM writes where it stopped to `.context/sessions.md`.
   Do this when the CLI warns you are close to the limit (or at natural break points): once the
   limit is reached, that LLM can no longer answer. If you missed it, the next LLM can still use
   `git_diff` and `git_log` to see the uncommitted work.
2. Switch to another LLM (Gemini CLI, Codex CLI, Claude Code) or another account of the same one.
3. Ask *"continue myapp from the last session"*. It reads the same brief and session diary and
   carries on, with no re-explaining and no pasting.

Spreading one project across multiple LLMs and multiple accounts this way turns several small
free-tier allowances into one continuous working day.

## Why

Switching between LLMs usually means re-explaining the project every time: pasting
`CLAUDE.md`, the decision log and "what we did yesterday". Each tool also wants its own
instruction file (`CLAUDE.md`, `GEMINI.md`, `AGENTS.md`...), which drift apart.

This server makes the **project repo itself** the single source of truth:

| What | Where it lives (in your project repo) | Written by |
|---|---|---|
| Project rules | `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` / `README.md` (first one found) | you |
| Decisions | `DECISIONS.md` (or `decision.md`, `docs/decisions.md`) | you, or any LLM via `add_decision` |
| Where the last LLM stopped | `.context/sessions.md` | any LLM via `log_session` |

Every LLM sees the same files, so there is nothing per LLM to keep in sync.

## Benefits (beyond "just tell the LLM to read the files")

If you use one CLI inside one repo, a line in `CLAUDE.md` like "read and update the session file"
gets you most of the way. crossLLM-memory adds:

1. **Fewer tokens per new session.** A long-running decision log grows large (one real project's
   `DECISIONS.md` is ~160k characters). "Read DECISIONS.md" loads all of it every session;
   `get_project_brief` sends ~8k: the latest decisions, recent sessions, file tree and commits in one call.
2. **Consistent memory from every LLM.** Decisions and session notes are written through
   `add_decision` / `log_session` in the same dated format. Told to "update the file", each LLM
   forgets or writes it differently.
3. **Zero per-tool setup.** No `CLAUDE.md` / `GEMINI.md` / `AGENTS.md` to keep in sync and no
   reminding each tool. Any new CLI or account gets the same rules automatically.
4. **Any project from anywhere.** Ask about `myapp` or `blog` from any folder by name, without opening it first.
5. **Seamless hand-off between LLMs and accounts.** "Continue from the last session" works the same
   everywhere (see the best use case above).
6. **Secrets stay out (partly).** The server's tools refuse `.env`, keys and similar files. A CLI
   started *inside* the project can still read them with its own built-in tools, so for full
   effect run the CLI from outside the project folder.
7. **Optional: browser LLMs.** The same server can run in HTTP mode, so ChatGPT or Claude.ai in the
   browser can read the brief, search and read code, and append decisions and session notes.
   Browser LLMs **cannot edit code** through it: the server has no edit tools, on purpose, and browser apps
   have no file access of their own. Use them for planning, review and discussion; code changes
   still happen in a CLI. See [browser LLMs](#optional-browser-llms-http-mode).

## How it works

```mermaid
flowchart LR
    C[Claude Code] -->|stdio| S
    G[Gemini CLI] -->|stdio| S
    X[Codex CLI] -->|stdio| S
    S["crossLLM-memory<br/>server.py &lt;project&gt;"] -->|read| R[(Project repo<br/>code · CLAUDE.md / AGENTS.md · DECISIONS.md)]
    S -->|append only| N[(DECISIONS.md<br/>.context/sessions.md)]
```

> **`CLAUDE.md` / `AGENTS.md` vs `.context/sessions.md`:** the rules file (`CLAUDE.md` or
> `AGENTS.md`) is written once when the project is set up. It holds what every LLM needs to know
> in general: layout, commands, safety rules. After that it rarely changes.
> `.context/sessions.md` is the file that is updated regularly: at the end of each session every
> LLM, Claude included, appends to it, so there is no need to keep rewriting `CLAUDE.md`.

1. Each CLI starts its own copy of `server.py` over **stdio**. It runs locally, opens no
   network port and needs no tunnel.
2. On connect, the server tells the LLM: *"ALWAYS call `get_project_brief` first."*
3. `get_project_brief` returns one compact bundle: the instruction file, the latest
   decisions, the last session summaries, a file tree and recent commits (a few KB instead
   of pasting everything).
4. The LLM then pulls only what it needs (`search` → `read_file` with line ranges, `git_diff` ...).
5. At the end you say **"save"**, and the LLM calls `log_session`. The next LLM, any brand,
   reads that summary in its brief.

You just ask naturally. A plain *"how is myapp doing?"* is enough. The server name
(`myapp-context`) tells the LLM which tools belong to that project.
The screenshots below come from a real project called `stonks`:

![Gemini answering from the project brief](docs/img/gemini-ask.svg)

## Tools

| Tool | What it does |
|---|---|
| `get_project_brief` | Instruction file + latest decisions + recent sessions + file tree + recent commits |
| `search` | Case-insensitive text search, optional file glob |
| `read_file` / `fetch` | Read a file, with line ranges (max 400 lines per call) |
| `list_files` | File tree up to a depth |
| `get_decisions` | Decisions file, optionally filtered by topic |
| `add_decision` | Append a dated decision (title, decision, reason, who made it) |
| `log_session` / `get_sessions` | Save / read session summaries for hand-off between LLMs |
| `git_log` / `git_diff` | Recent commits, uncommitted changes |

## Safety

![Self-test: secrets and path escapes refused](docs/img/tools.svg)

- **Read-only inside the project folder.** `..` and symlink escapes are refused.
- **Secrets are invisible.** `.env*`, keys (`*.pem`, `*.key`, `id_rsa*` ...), `*secret*`, `*token*`,
  `*credential*`, `*password*`, `*.db` and similar files are never listed, read or searched.
- **Only two writes**, both append-only: the decisions file and `.context/sessions.md`.
- **It never runs project code.** The only subprocess is read-only `git log` / `status` / `diff`.
- Whatever an LLM reads is sent to that LLM's provider, the same as pasting it.

## Install (one line)

Needs Python 3.10+, git, and at least one of
[Claude Code](https://docs.claude.com/en/docs/claude-code), [Gemini CLI](https://github.com/google-gemini/gemini-cli),
[Codex CLI](https://github.com/openai/codex).

```bash
curl -fsSL https://raw.githubusercontent.com/Ani-ii/crossLLM-memory/main/install.sh | bash
```

Install and register a project in one go:

```bash
curl -fsSL https://raw.githubusercontent.com/Ani-ii/crossLLM-memory/main/install.sh | bash -s -- myapp ~/code/myapp
```

It clones to `~/crossLLM-memory` (override with `CROSSLLM_DIR=...`), creates its own Python
venv, and registers the project in every supported CLI it finds. Run it again to update.

<details><summary>Manual install</summary>

```bash
git clone https://github.com/Ani-ii/crossLLM-memory.git ~/crossLLM-memory
cd ~/crossLLM-memory
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```
</details>

## Add a project (one command)

```bash
~/crossLLM-memory/add-project.sh <name> <folder-or-git-url>
```

```bash
~/crossLLM-memory/add-project.sh myapp ~/code/myapp
~/crossLLM-memory/add-project.sh blog https://github.com/you/blog.git     # clones to ~/blog
```

This registers `<name>-context` in whichever of **Claude Code, Gemini CLI and Codex CLI** are installed. Start a new
chat in any of them and ask *"how is myapp doing?"*. Add as many projects as you like; each
keeps its own decisions and sessions inside its own repo.

Check it:
```bash
.venv/bin/python selftest.py ~/myapp     # lists tools, checks secrets/escapes are refused
claude mcp list; gemini mcp list; codex mcp list
```

Remove a project:
```bash
claude mcp remove myapp-context -s user; gemini mcp remove -s user myapp-context; codex mcp remove myapp-context
```

## Daily use

| You say | The LLM uses |
|---|---|
| "How is myapp doing?" | `get_project_brief` |
| "Where is the alert code?" | `search` → `read_file` |
| "What did we decide about deployment?" | `get_decisions` |
| "What changed recently?" | `git_log` / `git_diff` |
| "Save: we decided to use X because Y" | `add_decision` |
| **"save"** (end of a chat) | `log_session` |
| "Continue from the last session" | `get_sessions` |

**Hand-off example:** finish a Gemini chat with *"save"*, open Codex tomorrow and ask *"continue
myapp from the last session"*. Codex reads the same `.context/sessions.md`. Commit
`DECISIONS.md` and `.context/sessions.md` with your code so the history travels with the repo.

### Per-CLI notes

- **Claude Code:** works from any folder. The CLIs ask permission before each tool call;
  choose "always allow" for the read-only tools.
- **Gemini CLI:** MCP servers only load in **trusted folders**. Run it from a dedicated folder
  (e.g. `~/llm-work`), not from inside the project, so its own shell tool stays away from your
  code. For one-shot `gemini -p` runs, pre-approve the read tools, e.g.
  `--allowed-mcp-server-names myapp-context --allowed-tools mcp_myapp-context_get_project_brief,...`;
  otherwise they are hidden in headless mode.
- **Codex CLI:** `add-project.sh` pre-approves the read-only tools in `~/.codex/config.toml`
  (`approval_mode = "approve"` per tool); `add_decision` / `log_session` still ask first. That also
  makes one-shot `codex exec --sandbox read-only "..."` work.

![Codex answering from the same project brief](docs/img/codex-ask.svg)

## Free-tier options (as of late 2026, check current terms)

| CLI | Free route |
|---|---|
| Gemini CLI | Free Gemini API key from AI Studio (daily request cap, Flash models). Put it in `~/.gemini/.env` as `GEMINI_API_KEY=...`. |
| Codex CLI | Sign in with a free ChatGPT account (limited usage). |
| Claude Code | Needs a paid Claude plan or API credits. |

## Optional: browser LLMs (HTTP mode)

Browser apps (ChatGPT, Claude.ai) can't start local processes, so they need an HTTPS URL.
What they can do through it: read the brief, search and read code, read and append decisions and
session notes. What they can't do: edit code or run anything. This is good for planning or reviewing in
a browser chat and then continuing the actual coding in a CLI from the same session notes.
Custom connectors may need a paid plan, depending on the app.

```bash
.venv/bin/python server.py ~/myapp            # HTTP on 127.0.0.1:8765
cloudflared tunnel --url http://127.0.0.1:8765 # or run on a server with a public IP + HTTPS
```

The endpoint is `https://<host>/<SECRET>/mcp`. The random secret (stored in `.mcp-secret`,
delete it to rotate) **is the password**, because browser connectors can't send custom auth
headers. Keep it private. Custom-connector support depends on each app and plan.

## Files

| File | Purpose |
|---|---|
| `server.py` | The MCP server (stdio for CLIs, HTTP for browser apps) |
| `install.sh` | One-line installer / updater |
| `add-project.sh` | Register a project in every installed CLI |
| `selftest.py` | Local check: tools + safety refusals |
| `test_client.py` | HTTP-mode smoke test (writes a test decision and session: run it against a scratch project) |

## License

MIT, see [LICENSE](LICENSE).
