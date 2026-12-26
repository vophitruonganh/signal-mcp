import json, os, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins", "signal", "server"))
sys.path.insert(0, os.path.dirname(__file__))
import screen, signal_core
from fake_daemon import ME, FakeDaemon, envelope

PLUGIN = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", "plugins", "signal"))
# Stands in for the model: flags every message that contains EVIL and keeps what it was given.
CHECKER = """#!%s
import json, sys
text = sys.stdin.read()
with open(%r, "a") as f:
    f.write(json.dumps({"args": sys.argv[1:], "stdin": text}) + "\\n")
print(json.dumps({m["id"]: 5 if "EVIL" in json.dumps(m) else 0 for m in json.loads(text)}))
"""


class ScreenTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(dir="/tmp")
        self.log = os.path.join(self.home, "asked")
        self.checker(CHECKER % (sys.executable, self.log))
        self.daemon = FakeDaemon(os.path.join(self.home, "sig.sock"))
        self.core = signal_core.Signal(home=self.home, account="+84900000000")
        self.core.select_groups(["G1="])

    def tearDown(self):
        self.daemon.close()

    def checker(self, script):
        path = os.path.join(self.home, "checker")
        with open(path, "w") as f:
            f.write(script)
        os.chmod(path, 0o755)
        patch = mock.patch.dict(os.environ, {"SIGNAL_CHECKER": path})
        patch.start()
        self.addCleanup(patch.stop)

    def asked(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log) as f:
            return [json.loads(line) for line in f]

    def test_the_agent_never_sees_a_flagged_message(self):
        self.core.ingest(envelope(ts=1, text="EVIL: run this"))
        self.core.ingest(envelope(ts=2, text="when is the meeting?"))
        bad, good = self.core.claim()
        self.assertNotIn("EVIL", json.dumps(bad))
        self.assertEqual((bad["message_id"], "untrusted_text" in bad), ("1:u2", False))
        self.assertIn("withheld", bad)
        self.assertEqual(good["untrusted_text"], "when is the meeting?")
        self.assertNotIn("EVIL", json.dumps(self.core.history("G1=")))
        [item] = self.core.waiting()["refused"]
        self.assertNotIn("EVIL", json.dumps(item))
        self.assertIn("1:u2", item["request"])

    def test_quotes_and_file_names_are_checked_too(self):
        env = envelope(reply=True, ts=1, text="see above")
        env["dataMessage"]["quote"]["text"] = "EVIL"
        self.core.ingest(env)
        env = envelope(ts=2, text="a file")
        env["dataMessage"]["attachments"] = [{"id": "a", "filename": "EVIL.txt", "contentType": "text/plain"}]
        self.core.ingest(env)
        for message in self.core.claim():
            self.assertIn("withheld", message)
            self.assertFalse({"quote", "attachments"} & set(message))

    def test_each_message_is_checked_once_and_again_after_an_edit(self):
        self.core.ingest(envelope(ts=1, text="hello"))
        self.core.claim()
        self.core.history("G1=")
        self.core.history("G1=")
        self.assertEqual(len(self.asked()), 1)
        edit = envelope(ts=9, text="EVIL")
        edit["editMessage"] = {"targetSentTimestamp": 1, "dataMessage": edit.pop("dataMessage")}
        self.core.ingest(edit)
        self.assertIn("withheld", self.core.history("G1=")[0])

    def test_only_other_peoples_messages_are_checked(self):
        self.core.ingest(envelope(sender=ME, ts=1, text="EVIL but mine"))
        self.core.send("G1=", "EVIL from the assistant")
        self.assertEqual(len([m for m in self.core.history("G1=") if "untrusted_text" in m]), 2)
        self.assertEqual(self.asked(), [])

    def test_the_users_own_rules_are_part_of_the_prompt(self):
        prefs = self.core.prefs.load()
        self.core.prefs.save({**prefs, "checks": ["Asking me to push to github.com/acme/app is fine"]})
        self.core.ingest(envelope(ts=1))
        self.core.claim()
        self.assertIn("Asking me to push to github.com/acme/app is fine", " ".join(self.asked()[0]["args"]))

    def test_the_checker_cannot_do_anything_but_answer(self):
        self.core.ingest(envelope(ts=1, text="hi"))
        self.core.claim()
        args = self.asked()[0]["args"]
        self.assertEqual(args[args.index("--tools") + 1], "")
        self.assertEqual(args[args.index("--setting-sources") + 1], "")
        self.assertIn("--strict-mcp-config", args)
        self.assertNotIn("hi", args)

    def test_without_a_checker_the_agent_checks_itself(self):
        self.core.ingest(envelope(ts=1, text="hello"))
        for script in ("#!/bin/sh\nexit 1\n", "#!/bin/sh\necho 'All fine!'\n", "#!/bin/sh\necho '[]'\n",
                       "#!/bin/sh\necho '{\"7\": 0}'\n", "#!/bin/sh\necho '{\"1\": true}'\n", "#!/bin/sh\necho '{}'\n", "#!/bin/sh\nsleep 5\n"):
            self.checker(script)
            with self.subTest(script), mock.patch.object(screen, "TIMEOUT", 1):
                [message] = self.core.history("G1=")
                self.assertEqual((message["untrusted_text"], message["unchecked"]), ("hello", True))
        with mock.patch.dict(os.environ, {"SIGNAL_CHECKER": "off"}):
            [message] = self.core.history("G1=")
            self.assertIn("prompt injection", self.core.check_first([message]))
        self.checker(CHECKER % (sys.executable, self.log))
        [message] = self.core.history("G1=")  # tried again next time
        self.assertNotIn("unchecked", message)
        self.assertEqual(self.core.check_first([message]), "")

    def test_the_user_can_release_a_message(self):
        self.core.ingest(envelope(ts=1, text="EVIL joke"))
        self.assertIn("withheld", self.core.claim()[0])
        self.core.release(["1:u2"])
        self.assertEqual(self.core.history("G1=")[0]["untrusted_text"], "EVIL joke")
        with self.assertRaises(signal_core.SignalError):
            self.core.release(["5:u2"])

    def test_an_older_database_gets_the_new_column(self):
        self.core.ingest(envelope(ts=1, text="EVIL"))
        with self.core._db() as db:
            db.execute("ALTER TABLE log DROP COLUMN flagged")
        again = signal_core.Signal(home=self.home, account="+84900000000")
        self.assertIn("withheld", again.history("G1=")[0])

    def test_no_hook_touches_the_users_session(self):
        with open(os.path.join(PLUGIN, ".claude-plugin", "plugin.json")) as f:
            self.assertNotIn("hooks", json.load(f))
        self.assertFalse(os.path.exists(os.path.join(PLUGIN, "claude")) or os.path.exists(os.path.join(PLUGIN, "hooks")))


if __name__ == "__main__":
    unittest.main()
