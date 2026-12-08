"""Self-test over stdio: lists the tools and checks that secrets / path escapes are refused.

    .venv/bin/python selftest.py ~/path/to/project
"""
import asyncio
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

HERE = Path(__file__).resolve().parent


async def main(project: str) -> None:
    params = StdioServerParameters(command=sys.executable,
                                   args=[str(HERE / "server.py"), project, "--stdio"])
    async with Client(params) as c:
        for t in (await c.list_tools()).tools:
            print(f"{t.name:<18} {t.description.splitlines()[0][:62]}")
        print()
        normal = next((n for n in ["README.md", "CLAUDE.md", "AGENTS.md"] if (Path(project) / n).is_file()), "README.md")
        for path in [".env", "../../etc/passwd", normal]:
            r = await c.call_tool("read_file", {"path": path, "end_line": 2})
            first = r.content[0].text.splitlines()[0][:70]
            print(f"read_file({path!r:<20}) -> {'ERROR ' if r.is_error else ''}{first}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "."))
