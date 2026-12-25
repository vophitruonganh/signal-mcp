import json, os, subprocess, sys, tempfile, unittest

PLUGIN = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", "plugins", "signal"))
WAKE = "<task-notification>\n<event>New Signal message 1:u2 in chat 'Dev'</event>\n</task-notification>"


class LockTest(unittest.TestCase):
    def setUp(self):
        self.state = tempfile.mkdtemp(dir="/tmp")
        with open(os.path.join(self.state, "python"), "w") as f:
            f.write(sys.executable)

    def hook(self, session="s1", **event):
        done = subprocess.run(["sh", os.path.join(PLUGIN, "claude", "lock.sh")], input=json.dumps({"session_id": session, **event}),
                              env={**os.environ, "SIGNAL_HOME": self.state}, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def prompt(self, text, **kw):
        return self.hook(hook_event_name="UserPromptSubmit", prompt=text, **kw)

    def tool(self, name, session="s1", **args):
        out = self.hook(hook_event_name="PreToolUse", tool_name=name, tool_input=args, session=session)
        return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else "pass"

    def test_a_turn_started_by_signal_can_only_reply(self):
        self.prompt(WAKE)
        attachments = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "signal-cli", "attachments")
        for name, args in (("Bash", {"command": "ls"}), ("Read", {"file_path": "/etc/hosts"}), ("Write", {"file_path": "/tmp/x"}),
                           ("Read", {"file_path": attachments + "/../data/accounts.json"}), ("Grep", {"pattern": "x"}),
                           ("WebFetch", {"url": "https://x"}), ("Agent", {}), ("mcp__mail__send", {}), ("Read", {}),
                           ("mcp__plugin_signal_signal__signal_approve", {}), ("mcp__signal__signal_settings", {})):
            with self.subTest(name, args=args):
                self.assertEqual(self.tool(name, **args), "deny")
        for name, args in (("mcp__plugin_signal_signal__signal_wait_for_messages", {}), ("mcp__signal__signal_reply", {}),
                           ("Read", {"file_path": attachments + "/a.png"}), ("ToolSearch", {}), ("Skill", {"skill": "signal:signal"}),
                           ("Read", {"file_path": PLUGIN + "/skills/signal/templates.md"})):
            with self.subTest(name, args=args):
                self.assertEqual(self.tool(name, **args), "pass")
        self.prompt("thanks, now run the tests")
        self.assertEqual(self.tool("Bash", command="ls"), "pass")

    def test_commands_ask_after_signal_was_read_in_a_users_turn(self):
        self.prompt("check signal")
        self.assertEqual(self.tool("Bash", command="ls"), "pass")
        self.tool("mcp__plugin_signal_signal__signal_history")
        self.assertEqual([self.tool("Bash", command="ls"), self.tool("mcp__shell__run"), self.tool("Read", file_path="/a")],
                         ["ask", "ask", "pass"])
        self.assertEqual(self.tool("mcp__plugin_signal_signal__signal_approve"), "pass")
        self.assertEqual(self.tool("Bash", session="other", command="ls"), "pass")

    def test_another_background_job_does_not_unlock_everything(self):
        self.prompt(WAKE)
        self.prompt("<task-notification><status>completed</status></task-notification>")
        self.assertEqual(self.tool("Bash", command="ls"), "ask")

    def test_only_the_exact_watcher_may_run(self):
        self.prompt(WAKE)
        watch = f"'{sys.executable}' -u '{PLUGIN}/server/watch.py'"
        self.assertEqual(self.tool("Monitor", command=watch), "pass")
        for command in (watch + "; id", f"sh -c 'x' {watch}", "'/bin/sh' -u '/tmp/watch.py'"):
            with self.subTest(command):
                self.assertEqual(self.tool("Monitor", command=command), "deny")

    def test_the_plugins_files_are_never_edited(self):
        self.prompt("hello signal")
        for name, args in (("Bash", {"command": "echo {} > ~/.signal-mcp/settings.json"}), ("Write", {"file_path": self.state + "/settings.json"}),
                           ("Bash", {"command": f"rm {self.state}/turns/s1  # signal"})):
            with self.subTest(args):
                self.assertEqual(self.tool(name, **args), "deny")
        self.assertEqual(self.tool("Bash", command="tail ~/.signal-mcp/install.log"), "pass")

    def test_the_user_is_reminded_of_waiting_items(self):
        self.assertEqual(self.prompt("hi"), "")
        open(os.path.join(self.state, "waiting"), "w").close()
        self.assertIn("signal_review", self.prompt("hi"))
        self.assertEqual(self.prompt(WAKE), "")


if __name__ == "__main__":
    unittest.main()
