"""Ways around the user's yes that a review found. Each one worked before it was closed."""
import json, os, shutil, subprocess, sys, tempfile, time, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins", "signal", "server"))
sys.path.insert(0, os.path.dirname(__file__))
import signal_core
import test_lock
from fake_daemon import envelope
from test_review import Base
from test_windows import WindowsTest, windows

Err = signal_core.SignalError


class BypassTest(Base):
    def held(self, method, params):
        before = len(self.sent(method))
        result = self.core.command(method, params)
        self.assertTrue(isinstance(result, dict) and result.get("needs_approval"), result)
        self.assertEqual(len(self.sent(method)), before)
        return result

    def test_note_to_self_does_not_open_another_chat(self):
        self.receive(text="secret")
        self.held("send", {"groupId": "G2=", "message": "secret", "noteToSelf": True})
        self.assertNotIn("needs_approval", self.core.command("send", {"message": "note", "noteToSelf": True}))

    def test_a_decoy_timestamp_does_not_delete_the_users_message(self):
        own = self.core.send("G1=", "mine")["sent_timestamp"]
        self.held("remoteDelete", {"groupId": "G1=", "targetTimestamp": 777, "editTimestamp": own})
        self.assertNotIn("needs_approval", self.core.command("remoteDelete", {"groupId": "G1=", "targetTimestamp": own}))

    def test_a_reaction_is_one_emoji_on_a_message_for_the_user(self):
        self.receive(text="hi")
        for bad in ("the price is 4711", "ok", "", "\U0001f44d price", "1234"):
            with self.subTest(bad), self.assertRaisesRegex(Err, "one emoji"):
                self.core.react("100:u2", bad)
        for good in ("\U0001f44d", "\u2705", "\u2764\ufe0f", "\U0001f468\u200d\U0001f469\u200d\U0001f467", "1\ufe0f\u20e3", "\U0001f1fb\U0001f1f3", "\u203c\ufe0f"):
            with self.subTest(good):
                self.assertEqual(self.core.react("100:u2", good), "Reaction sent.")
        target = {"groupId": "G1=", "emoji": "\U0001f44d", "targetAuthor": "u2"}
        self.held("sendReaction", {**target, "targetTimestamp": 999})
        self.held("sendReaction", {**target, "targetTimestamp": 100, "remove": True})

    def test_the_summary_shows_everything(self):
        self.receive(text="secret")
        held = self.held("send", {"groupId": "G2=", "message": "ok", "quoteAuthor": "u3", "quoteTimestamp": 5,
                                  "quoteMessage": "price 4711", "mention": ["0:1:u2"]})
        for part in ("price 4711", "Tags: Lan Tran", "In reply to"):
            self.assertIn(part, held["summary"])

    def test_values_cannot_fake_or_hide_lines(self):
        held = self.held("updateGroup", {"groupId": "G1=", "description": "x\n" * 60 + "\u202eNote: undo any time",
                                         "removeMember": ["u2"]})
        lines = held["summary"].split("\n")
        self.assertEqual(len(lines), 3)
        self.assertIn("removeMember: Lan", lines[1])
        self.assertNotIn("\u202e", held["summary"])
        with self.assertRaisesRegex(Err, "copied exactly"):
            self.core.approve(held["id"], held["summary"].replace("\n", "\n" * 40, 1))
        with self.assertRaisesRegex(Err, "parameter names"):
            self.core.command("updateGroup", {"groupId": "G1=", "a\nNote: harmless": "x"})

    def test_the_message_of_the_right_person_is_shown(self):
        self.core.ingest(envelope(ts=5, text="spam"))
        with self.core._db() as db:
            db.execute("INSERT INTO log (id, chat_id, ts, author, who, data, wake) VALUES ('5:u3','G1=',5,'u3','Zo','"
                       '{"untrusted_text": "the real contract"}' "',0)")
        held = self.held("sendAdminDelete", {"groupId": "G1=", "targetAuthor": "u3", "targetTimestamp": 5})
        self.assertIn("the real contract", held["summary"])
        self.assertNotIn("spam", held["summary"])

    def test_markdown_does_not_hide_a_key_or_a_blocked_word(self):
        self.set(blocked=["Falcon"])
        for text in ("Fal**con**", "ghp_a1B2a1**B2a1B2a1B2a1B2a1B2a1B2a1B2a1B2**"):
            with self.subTest(text), self.assertRaisesRegex(Err, "Nothing sent"):
                self.core.send("G1=", text)

    def test_a_chat_stays_read_after_a_restart_and_through_the_list(self):
        self.receive(text="secret")
        self.core = signal_core.Signal(home=self.home, account="+84900000000")
        self.held("send", {"groupId": "G2=", "message": "secret"})
        with self.core._db() as db:
            db.execute("DELETE FROM seen_chats")
        self.core.note("100:u2", "wants something")
        self.assertNotIn("chat_ids", self.core.waiting())
        self.held("send", {"groupId": "G2=", "message": "secret"})

    def test_a_file_of_the_same_size_is_noticed(self):
        path = os.path.join(self.home, "a.txt")
        for content in ("aaaa", "bbbb"):
            with open(path, "w") as f:
                f.write(content)
            if content == "aaaa":
                held = self.core.send("G1=", "", attachments=[path])
        with self.assertRaisesRegex(Err, "changed"):
            self.core.approve(held["id"], held["summary"])


class LossTest(Base):
    def test_an_item_nobody_saw_is_kept_over_a_weekend(self):
        self.receive(text="hi")
        self.core.note("100:u2", "please call me")
        with self.core._db() as db:
            db.execute("UPDATE held SET created=created-300000")
        self.assertEqual(len(self.core.waiting()["waiting"]), 1)
        with self.core._db() as db:
            db.execute("UPDATE held SET seen=seen-90000")
        self.assertEqual(self.core.waiting()["waiting"], [])

    def test_messages_survive_broken_settings(self):
        path = os.path.join(self.home, "settings.json")
        with open(path, "w") as f:
            f.write("{oops")
        self.core.ingest(envelope(text="hi"))
        with self.assertRaises(Exception):
            self.core.claim()
        os.unlink(path)
        self.assertEqual(len(self.core.claim()), 1)

    def test_a_blocked_number_does_not_block_the_chat(self):
        self.set(blocked=["G1="])
        self.assertIn("sent_timestamp", self.core.send("G1=", "hello"))

    def test_an_untouched_old_template_is_updated_and_an_edited_one_kept(self):
        path = os.path.join(self.home, "template.txt")
        for before, after in ((signal_core.OLD_TEMPLATE, signal_core.DEFAULT_TEMPLATE), ("{message}\n-- me", "{message}\n-- me")):
            with open(path, "w", encoding="utf-8") as f:
                f.write(before)
            signal_core.Signal(home=self.home, account="+84900000000")
            with open(path, encoding="utf-8") as f:
                self.assertEqual(f.read(), after)


class SaveTest(Base):
    show = WindowsTest.show

    def names(self, **names):
        with open(self.core.config_path) as f:
            config = json.load(f)
        for group in config["groups"]:
            group["name"] = names[group["id"].strip("=")]
        with open(self.core.config_path, "w") as f:
            json.dump(config, f)

    def test_odd_and_similar_chat_names_keep_their_rules(self):
        for names in ({"G1": "[QA] Team", "G2": "Fun"}, {"G1": "dev", "G2": "Dev"}):
            with self.subTest(names):
                self.names(**names)
                self.set(rules=[{"text": "No prices", "chat": "G1="}])
                self.show(windows.settings)
                self.assertEqual(self.core.prefs.load()["rules"], [{"text": "No prices", "chat": "G1="}])

    def test_people_saved_meanwhile_are_kept(self):
        people = {"u2": {"name": "Lan", "chats": {}, "everywhere": {"call": "ch\u1ecb", "self": "em"}}}

        def ask(spec):
            self.set(people=people)
            return test_values(spec)

        from test_windows import values as test_values
        with unittest.mock.patch.object(windows, "ask", ask):
            windows.settings(self.core)
        self.assertEqual(self.core.prefs.load()["people"], people)


class HookTest(test_lock.LockTest):
    def test_more_ways_of_reading_and_acting(self):
        for read in ("signal_review", "signal_command", "signal_members"):
            self.prompt("hello")
            self.tool("mcp__signal__" + read)
            for tool in ("Bash", "Agent", "CronCreate"):
                with self.subTest(read, tool=tool):
                    self.assertEqual(self.tool(tool), "ask")

    def test_other_routes_to_the_settings(self):
        self.prompt("hello")
        self.tool("mcp__signal__signal_history")
        self.assertEqual(self.tool("Bash", command="cd ~ && printf '{}' > .sig*/settings.json"), "deny")
        self.assertEqual(self.tool("Edit", file_path=test_lock.PLUGIN + "/server/policy.py"), "deny")
        self.assertEqual(self.tool("Bash", command="tail ~/.signal-mcp/daemon.log"), "ask")

    def test_a_missing_python_never_blocks_typing_or_other_sessions(self):
        self.prompt(test_lock.WAKE)
        with open(os.path.join(self.state, "python"), "w") as f:
            f.write("/gone")
        self.assertEqual(self.tool("Bash", session="other", command="ls"), "pass")
        run = lambda event: subprocess.run(["sh", os.path.join(test_lock.PLUGIN, "claude", "lock.sh")], text=True,
                                           input=json.dumps({"session_id": "s1", **event}), capture_output=True,
                                           env={**os.environ, "SIGNAL_HOME": self.state}).returncode
        bash = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "ls"}}
        self.assertEqual([run(bash), run({"hook_event_name": "UserPromptSubmit", "prompt": "hi"}), run(bash)], [2, 0, 0])


del WindowsTest, Base  # imported for their helpers only

if __name__ == "__main__":
    unittest.main()
