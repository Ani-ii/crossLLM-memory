"""Quick self-test: python test_client.py <url>"""
import asyncio, sys
from mcp import Client

async def main(url):
    async with Client(url) as c:
        tools = await c.list_tools()
        print("TOOLS:", [t.name for t in tools.tools])
        async def call(name, **a):
            r = await c.call_tool(name, a)
            txt = "\n".join(getattr(x, "text", "") for x in r.content)
            print(f"\n=== {name}({a}) {'[ERROR]' if r.is_error else ''}\n{txt[:700]}")
        await call("get_project_brief")
        await call("search", query="sell")
        await call("read_file", path="src/bot.py", start_line=4)
        await call("read_file", path=".env")                 # must be blocked
        await call("read_file", path="../../../etc/passwd")  # must be blocked
        await call("search", query="supersecret")            # must find nothing
        await call("add_decision", title="Broker", decision="Use Zerodha API", reason="cheap", made_by="test")
        await call("log_session", summary="Tested server", llm="test", next_steps="connect ChatGPT")
        await call("get_decisions", topic="broker")
        await call("get_sessions")

asyncio.run(main(sys.argv[1]))
