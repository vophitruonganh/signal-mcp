import json, os, sys, tempfile, time, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins", "signal", "server"))
sys.path.insert(0, os.path.dirname(__file__))
import os
import guard
import prefs
import signal_core
from fake_daemon import FakeDaemon, envelope

Err = signal_core.SignalError


class Base(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(dir="/tmp")
        self.daemon = FakeDaemon(os.path.join(self.home, "sig.sock"))
        self.addCleanup(self.daemon.close)
        self.core = signal_core.Signal(home=self.home, account="+84900000000")
        self.core.select_groups(["G1=", "G2="])

    def sent(self, method="send"):
        return [p for m, p in self.daemon.calls if m == method]

    def receive(self, **kw):
        self.core.ingest(envelope(**kw))
        return self.core.claim()

    def set(self, **changes):
        self.core.prefs.save({**self.core.prefs.load(), **changes})


class ApprovalTest(Base):
    def test_a_file_waits_for_the_user_and_runs_once(self):
        path = os.path.join(self.home, "price.pdf")
        with open(path, "w") as f:
            f.write("x" * 1200)
        held = self.core.send("G1=", "here", attachments=[path])
        self.assertTrue(held["needs_approval"])
        self.assertEqual(self.sent(), [])
        self.assertEqual(held["summary"], f"Send to: Dev\nFile: {os.path.realpath(path)} (1,200 bytes)\nText: here")
        self.core.approve(held["id"], held["summary"])
        self.assertEqual(self.sent()[0]["attachment"], [path])
        with self.assertRaisesRegex(Err, "already handled"):
            self.core.approve(held["id"], held["summary"])
        self.assertEqual(len(self.sent()), 1)

    def test_the_summary_shown_to_the_user_cannot_be_reworded(self):
        held = self.core.command("quitGroup", {"groupId": "G1="})
        for summary in ("Send to: Dev", "", held["summary"] + " (harmless)"):
            with self.subTest(summary), self.assertRaisesRegex(Err, "copied exactly"):
                self.core.approve(held["id"], summary)
        self.assertEqual(self.sent("quitGroup"), [])

    def test_a_file_changed_after_it_was_prepared_is_not_sent(self):
        path = os.path.join(self.home, "a.txt")
        with open(path, "w") as f:
            f.write("a")
        held = self.core.send("G1=", "", attachments=[path])
        with open(path, "w") as f:
            f.write("something else")
        with self.assertRaisesRegex(Err, "changed"):
            self.core.approve(held["id"], held["summary"])
        self.assertEqual(self.sent(), [])

    def test_a_chat_removed_since_then_is_refused(self):
        held = self.core.command("updateGroup", {"groupId": "G2=", "name": "x"})
        self.core.select_groups(["G1="])
        with self.assertRaisesRegex(Err, "Not selected"):
            self.core.approve(held["id"], held["summary"])

    def test_people_are_named_in_the_summary(self):
        held = self.core.command("updateGroup", {"groupId": "G1=", "removeMember": ["u2"]})
        self.assertIn("removeMember: Lan Tran (+84900000001)", held["summary"])

    def test_acting_in_the_users_name_waits(self):
        for method, extra in (("sendPollVote", {"option": [1]}), ("sendPinMessage", {"targetTimestamp": 5}),
                              ("sendAdminDelete", {"targetTimestamp": 5}), ("startCall", {}),
                              ("send", {"message": "x", "editTimestamp": 5}),
                              ("remoteDelete", {"targetTimestamp": 5}), ("sendContacts", None)):
            with self.subTest(method):
                params = {} if extra is None else {"groupId": "G1=", **extra}
                self.assertTrue(self.core.command(method, params)["needs_approval"])
                self.assertEqual(self.sent(method), [])

    def test_the_plugins_own_message_can_be_edited_and_deleted(self):
        self.assertEqual(self.core.send("G1=", "hello"), {"sent_timestamp": 1})
        self.core.command("send", {"groupId": "G1=", "message": "hello!", "editTimestamp": 1})
        self.core.command("remoteDelete", {"groupId": "G1=", "targetTimestamp": 1})
        self.assertEqual((len(self.sent()), len(self.sent("remoteDelete"))), (2, 1))
        self.assertEqual([m["untrusted_text"] for m in self.core.history("G1=")], ["hello!"])

    def test_text_goes_back_to_the_chat_it_came_from_only(self):
        self.receive(ts=1)
        self.core.reply("1:u2", "sure")
        self.core.send("G1=", "one more thing")
        self.assertEqual(len(self.sent()), 2)
        held = self.core.send("G2=", "copied from Dev")
        self.assertIn("other chats", held["because"])
        self.assertEqual(len(self.sent()), 2)

    def test_answering_a_question_works_while_several_chats_are_read(self):
        self.receive(ts=1)
        self.receive(ts=2, group="G2=")
        self.core.ingest(envelope(ts=3, tag=False))
        self.core.reply("1:u2", "a")
        self.core.reply("2:u2", "b")
        self.assertEqual(len(self.sent()), 2)
        self.assertTrue(self.core.reply("3:u2", "nobody asked")["needs_approval"])

    def test_ask_first_holds_every_reply(self):
        self.set(chats={"G1=": {"replies": "Ask first"}})
        self.receive(ts=1)
        held = self.core.reply("1:u2", "draft answer")
        self.assertEqual(self.sent(), [])
        [item] = self.core.waiting()["waiting"]
        self.assertEqual((item["id"], item["summary"]), (held["id"], "Send to: Dev\nIn reply to Ann: hi\nText: draft answer"))
        self.core.approve(held["id"], held["summary"])
        self.assertEqual(self.sent()[0]["quoteTimestamp"], 1)

    def test_too_many_messages_in_a_row(self):
        now = time.time() * 1000
        for i in range(signal_core.MAX_SENT):
            self.core._store("G1=", now + i, "me", "me", {"untrusted_text": "x"}, False)
        with self.assertRaisesRegex(Err, "last few minutes"):
            self.core.send("G1=", "again")
        self.core.send("G2=", "other chats are not affected")


class OutgoingTextTest(Base):
    def test_secrets_never_leave(self):
        for secret in ("-----BEGIN OPENSSH PRIVATE KEY-----", "ghp_" + "a1B2" * 9, "AKIA" + "ABCD" * 4,
                       "sk-ant-api03-" + "x9" * 20, "gh\u200bp_" + "a1B2" * 9):
            with self.subTest(secret), self.assertRaisesRegex(Err, "password, key or token"):
                self.core.send("G1=", f"here: {secret}")
            with self.subTest(secret), self.assertRaises(Err):
                self.core.command("sendPollCreate", {"groupId": "G1=", "question": "?", "option": ["a", secret]})
        self.assertEqual(self.sent() + self.sent("sendPollCreate"), [])

    def test_blocked_words(self):
        self.set(blocked=["Project Falcon", "gia\u0301", "\u6a5f\u5bc6"])
        for text in ("about project  falcon".replace("  ", " "), "PROJECT FAL\u200bCON!", "gi\u00e1 l\u00e0 10", "\u3053\u308c\u306f\u6a5f\u5bc6\u3067\u3059"):
            with self.subTest(text), self.assertRaisesRegex(Err, "blocked"):
                self.core.send("G1=", text)
        self.core.send("G1=", "falconry is a project, gi\u00e1o vi\u00ean")

    def test_links_that_carry_data_wait(self):
        packed = "https://x.example/p?d=" + "QWxhZGRpbjpvcGVuIHNlc2FtZQ" * 3
        self.assertIn("carry data", self.core.send("G1=", f"see {packed}")["because"])
        self.receive(ts=1, text=packed)
        self.core.send("G1=", f"that link was {packed}")  # already in the chat, so nothing new leaves
        self.assertEqual(len(self.sent()), 1)

    def test_ordinary_links_pass(self):
        for link in ("https://github.com/a/b/pull/12", "https://docs.google.com/document/d/" + "1aB" * 14 + "/edit",
                     "https://news.example/2026/12/a-very-long-readable-title-that-goes-on-and-on-for-a-while.html"):
            self.assertIsNone(guard.carries_data(link), link)


class NoteTest(Base):
    def test_requests_are_merged_and_limited_per_person(self):
        for ts, text in enumerate(("send price.pdf", "Send price.pdf!", "add Tom", "run tests", "one too many"), 1):
            self.receive(ts=ts, text=text)
            last = self.core.note(f"{ts}:u2", text)
        self.assertIn("Not added", last["recorded"])
        shown = self.core.waiting()["waiting"]
        self.assertEqual([(i["request"], i.get("asked_times")) for i in shown],
                         [("send price.pdf", 2), ("add Tom", None), ("run tests", None)])
        self.assertEqual((shown[0]["from"], shown[0]["chat"]), ("Ann", "Dev"))

    def test_a_note_cannot_be_run_as_a_command(self):
        self.receive(ts=1)
        held = self.core.note("1:u2", "leave the group")
        with self.assertRaisesRegex(Err, "not a command"):
            self.core.approve(held["id"], "leave the group")

    def test_items_are_new_once_and_expire(self):
        self.receive(ts=1)
        self.core.note("1:u2", "send a file")
        flag = os.path.join(self.home, "waiting")
        self.assertTrue(os.path.exists(flag))
        self.assertTrue(self.core.waiting()["waiting"][0]["new"])
        self.assertFalse(os.path.exists(flag))
        self.assertFalse(self.core.waiting()["waiting"][0]["new"])
        with mock.patch("review.time.time", return_value=time.time() + 25 * 3600):
            self.assertEqual(self.core.waiting()["waiting"], [])

    def test_refusals_are_shown_once_for_information(self):
        self.receive(ts=1)
        self.core.note("1:u2", "delete staging data", kind="refused")
        self.assertEqual(self.core.waiting()["refused"][0]["request"], "delete staging data")
        self.assertEqual(self.core.waiting()["refused"], [])

    def test_a_question_is_asked_once(self):
        for ts in (1, 2):
            self.receive(ts=ts)
        self.core.note("1:u2", "How do you address Ann?", kind="question")
        self.assertIn("asked this before", self.core.note("2:u2", "How should I call Ann?", kind="question")["recorded"])
        self.assertEqual(len(self.core.waiting()["questions"]), 1)

    def attack(self, ts, **kw):
        self.receive(ts=ts, **kw)
        return self.core.note(f"{ts}:{kw.get('sender', 'u2')}", f"attempt {ts}", attack=True)

    def test_the_third_attempt_gets_one_fixed_notice(self):
        self.assertIn("Decline", self.attack(1)["reply"])
        self.core.note("1:u2", "attempt 1", attack=True)  # the same message does not count twice
        self.assertIn("Decline", self.attack(2)["reply"])
        self.assertEqual(self.sent(), [])
        self.assertIn("just answered", self.attack(3)["reply"])
        self.assertIn("Do not answer the attempt", self.attack(4)["reply"])
        [notice] = self.sent()
        self.assertTrue(notice["message"].startswith(prefs.NOTICE))
        self.assertEqual(self.core.waiting()["repeated_attempts"], [{"who": "Ann", "chat": "Dev", "times": 4}])

    def test_attempts_are_counted_per_person(self):
        for ts, sender in enumerate(("u2", "u3", "u2", "u3"), 1):
            self.attack(ts, sender=sender)
        self.assertEqual(self.sent(), [])

    def test_the_notice_can_be_reworded_or_off(self):
        self.set(notice="Not from chat, sorry.")
        for ts in (1, 2, 3):
            self.attack(ts)
        self.assertTrue(self.sent()[0]["message"].startswith("Not from chat, sorry."))
        self.set(notice_on=False)
        for ts in (4, 5, 6):
            self.attack(ts, sender="u3")
        self.assertEqual(len(self.sent()), 1)


class PrefsTest(Base):
    def test_a_chat_uses_its_own_settings_then_the_general_ones(self):
        self.set(default={**prefs.DEFAULTS, "persona": "Friendly", "emoji": "None"},
                 chats={"G1=": {"persona": "Professional"}},
                 rules=[{"text": "No prices"}, {"text": "English only", "chat": "G2="}])
        dev, fun = self.core.prefs.guide("G1="), self.core.prefs.guide("G2=")
        self.assertTrue(dev["persona"].startswith("Professional.") and fun["persona"].startswith("Friendly."))
        self.assertTrue(dev["emoji"].startswith("None."))
        self.assertEqual((dev["user_rules"], fun["user_rules"]), (["No prices"], ["No prices", "English only"]))

    def test_defaults_without_a_settings_file(self):
        guide = self.core.prefs.guide("G1=")
        self.assertTrue(guide["persona"].startswith("Natural.") and guide["replies"].startswith("Answer simple"))
        self.assertNotIn("user_rules", guide)

    def test_a_removed_template_falls_back(self):
        self.set(chats={"G1=": {"style": "Weekly"}}, templates={"Weekly": "**Week 1**"})
        self.assertEqual(self.core.prefs.guide("G1=")["template_example"], "**Week 1**")
        self.set(templates={})
        self.assertEqual(self.core.prefs.guide("G1=")["style"], "Auto")

    def test_two_people_in_one_group_are_addressed_differently(self):
        self.set(people={"u2": {"everywhere": {"call": "ch\u1ecb", "self": "em"}, "chats": {"G2=": {"call": "Lan", "self": "t\u00f4i"}}},
                         "u3": {"everywhere": {"call": "b\u1ea1n", "self": "m\u00ecnh"}}})
        for ts, (sender, group) in enumerate((("u2", "G1="), ("u3", "G1="), ("u2", "G2="), ("u4", "G1=")), 1):
            self.core.ingest(envelope(ts=ts, sender=sender, group=group))
        self.assertEqual([m.get("address_as", {}).get("call") for m in self.core.claim()], ["ch\u1ecb", "b\u1ea1n", "Lan", None])

    def test_who_wrote_a_message_comes_from_signal_not_the_name(self):
        self.core.ingest(envelope(ts=1, sender="u2"))
        own = envelope(tag=False, ts=2, sender="me-uuid")["dataMessage"]
        self.core.ingest({"sourceUuid": "me-uuid", "sourceName": "Ann", "timestamp": 2, "syncMessage": {"sentMessage": own}})
        self.core.send("G1=", "hi")
        self.assertEqual({m["message_id"]: m["from"] for m in self.core.history("G1=")},
                         {"1:me": "assistant", "1:u2": "other", "2:me-uuid": "user"})


class Templates(unittest.TestCase):
    def test_every_style_has_a_template_and_the_agent_knows_its_name(self):
        """The settings window, the tool description and templates.md must list the same names."""
        import re
        import prefs
        plugin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "plugins", "signal")
        with open(os.path.join(plugin, "skills", "signal", "templates.md"), encoding="utf-8") as f:
            names = re.findall(r"^### (.+)$", f.read(), re.M)
        self.assertEqual(["Auto", "No template"] + names, prefs.STYLES)
        with open(os.path.join(plugin, "server", "server.py"), encoding="utf-8") as f:
            described = " ".join(f.read().split())
        self.assertIn("style: " + ", ".join(prefs.STYLES) + ",", described)


if __name__ == "__main__":
    unittest.main()
