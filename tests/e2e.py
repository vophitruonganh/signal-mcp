"""Run the real server over MCP against a fake daemon. uv run tests/e2e.py [server command...]"""
# /// script
# requires-python = ">=3.10"
# dependencies = ["mcp>=1.23,<2"]
# ///
import asyncio, json, os, sys, tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fake_daemon import FakeDaemon, envelope


async def main():
    home = tempfile.mkdtemp(dir="/tmp")
    daemon = FakeDaemon(os.path.join(home, "sig.sock"))
    with open(os.path.join(home, "config.json"), "w") as f:
        json.dump({"groups": [{"id": "G1=", "name": "Dev"}]}, f)
    command = sys.argv[1:] or ["uv", "run", "--script", os.path.join(HERE, "..", "plugins", "signal", "server", "server.py")]
    with open(os.path.join(home, "osascript"), "w") as f:  # stands in for the user picking in the window
        f.write("#!/bin/sh\ncase \"$*\" in\n*'Allow this'*) echo '{}' ;;\n*form_window*) echo CANCELLED ;;\n"
                "*) echo '[1]' ;;\nesac\n")
    os.chmod(os.path.join(home, "osascript"), 0o755)
    params = StdioServerParameters(
        command=command[0], args=command[1:],
        env={**os.environ, "SIGNAL_HOME": home, "SIGNAL_ACCOUNT": "+84900000000",
             "PATH": home + ":" + os.environ["PATH"]},
    )
    async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        print("tools:", [t.name for t in (await s.list_tools()).tools])

        async def call(name, args={}):
            res = await s.call_tool(name, args)
            assert not res.isError, res.content
            return res

        assert not any("select" in t.name for t in (await s.list_tools()).tools), "the agent must not select chats"
        await call("signal_status")
        await asyncio.sleep(1)
        daemon.push(envelope())
        got = json.loads((await call("signal_wait_for_messages", {"timeout_seconds": 5})).content[0].text)
        assert got["messages"][0]["message_id"] == "100:u2", got
        await call("signal_reply", {"message_id": "100:u2", "text": "ok"})
        await call("signal_react", {"message_id": "100:u2"})
        assert [m for m, _ in daemon.calls][-2:] == ["send", "sendReaction"]
        bad = await s.call_tool("signal_send", {"chat_id": "G2=", "text": "x"})
        assert bad.isError
        assert [p.name for p in (await s.list_prompts()).prompts] == ["choose", "settings"]
        listed = {t.name: t for t in (await s.list_tools()).tools}
        hints = {n: t.annotations and [t.annotations.readOnlyHint, t.annotations.destructiveHint,
                                       t.annotations.idempotentHint, t.annotations.openWorldHint] for n, t in listed.items()}
        assert all(h and all(isinstance(v, bool) for v in h) for h in hints.values()), hints
        assert {n for n, h in hints.items() if h[0]} == {"signal_status", "signal_list_groups", "signal_members",
                                                         "signal_history", "signal_help"}, hints
        assert {n for n, h in hints.items() if h[1]} == {"signal_command", "signal_approve"}, hints
        assert listed["signal_approve"].meta == {"anthropic/requiresUserInteraction": True}
        assert got["how_to_reply"]["G1="]["persona"].startswith("Natural"), got
        path = os.path.join(home, "a.txt")
        with open(path, "w") as f:
            f.write("hello")
        before = len(daemon.calls)
        held = json.loads((await call("signal_send", {"chat_id": "G1=", "text": "file", "attachments": [path]})).content[0].text)
        assert held["needs_approval"] and "send" not in [m for m, _ in daemon.calls[before:]], held
        wrong = await s.call_tool("signal_approve", {"id": held["id"], "summary": "Send a greeting"})
        assert wrong.isError
        done = await call("signal_approve", {"id": held["id"], "summary": held["summary"]})  # through the window
        assert "Allowed" in done.content[0].text and "send" in [m for m, _ in daemon.calls[before:]], done
        note = await call("signal_note_for_user", {"message_id": "100:u2", "request": "restart it", "effect": "runs a command"})
        assert "On the user's list" in note.content[0].text
        waiting = json.loads((await call("signal_review")).content[0].text)
        assert [w["request"] for w in waiting["waiting"]] == ["restart it"], waiting
        assert "kept the settings" in (await call("signal_settings", {"persona": "Friendly"})).content[0].text
        got = json.loads((await call("signal_choose_chats")).content[0].text)
        assert got == {"window": "the user finished choosing", "selected_chats": ["Fun"]}, got
    print("E2E OK")


asyncio.run(main())
