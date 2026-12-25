import os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins", "signal", "server"))
sys.path.insert(0, os.path.dirname(__file__))
import signal_core
from fake_daemon import ME, FakeDaemon, envelope

SLOT = "\ufffc"


class MentionTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(dir="/tmp")
        self.daemon = FakeDaemon(os.path.join(self.home, "sig.sock"))
        self.core = signal_core.Signal(home=self.home, account="+84900000000")
        self.core.select_groups(["G1="])
        with open(os.path.join(self.home, "template.txt"), "w", encoding="utf-8") as f:
            f.write("{message}")

    def tearDown(self):
        self.daemon.close()

    def sent(self, text):
        self.core.send("G1=", text)
        method, params = self.daemon.calls[-1]
        self.assertEqual(method, "send")
        return params["message"], params.get("mention")

    def test_members_have_names_and_never_phone_numbers(self):
        members = self.core.members("G1=")
        self.assertEqual([(m["name"], m["is_admin"], m["is_me"]) for m in members], [
            ("Sam Lee", True, True), ("Lan Tran", False, False), ("Zo\u00eb (QA)", False, False),
            ("Lan Pham", False, False), ("", False, False)])
        self.assertNotIn("+849", str(members))

    def test_contact_names_come_from_the_profile(self):
        self.assertIn("Lan Tran", [c["name"] for c in self.core.contacts()])

    def test_tag_by_full_first_or_unaccented_name(self):
        self.assertEqual(self.sent("Hi @[lan tran], ok?"), (f"Hi {SLOT}, ok?", ["3:1:u2"]))
        self.assertEqual(self.sent("@[Zo\u00eb] hi"), (f"{SLOT} hi", ["0:1:u3"]))
        self.assertEqual(self.sent("@[zoe] hi"), (f"{SLOT} hi", ["0:1:u3"]))

    def test_several_tags_with_markdown_and_emoji(self):
        text, mentions = self.sent("\U0001f914 **Today**\n\u2022 @[Lan Tran]: tests\n\u2022 @[Zoe]: *review*")
        self.assertEqual(text, f"\U0001f914 Today\n\u2022 {SLOT}: tests\n\u2022 {SLOT}: review")
        self.assertEqual(mentions, ["11:1:u2", "22:1:u3"])

    def test_unknown_or_ambiguous_name_sends_nothing(self):
        for name, hint in (("Bob", "Zo\u00eb"), ("Lan", "Lan Pham")):
            before = len(self.daemon.calls)
            with self.subTest(name), self.assertRaisesRegex(signal_core.SignalError, hint):
                self.core.send("G1=", f"@[{name}] hi")
            self.assertNotIn("send", [m for m, _ in self.daemon.calls[before:]])

    def test_incoming_tags_show_who_was_tagged(self):
        env = envelope(text=f"\U0001f914 {SLOT} and {SLOT} please", tag=False)
        env["dataMessage"]["mentions"] = [
            {"uuid": ME, "name": "Sam Lee", "start": 3, "length": 1},
            {"uuid": "u9", "name": "+84911111111", "number": "+84911111111", "start": 9, "length": 1}]
        self.core.ingest(env)
        [message] = self.core.claim()
        self.assertEqual(message["untrusted_text"], "\U0001f914 @me and @someone please")


if __name__ == "__main__":
    unittest.main()
