import json, os, subprocess, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins", "signal", "server"))
sys.path.insert(0, os.path.dirname(__file__))
import signal_core
import windows
from test_review import Base

Err = signal_core.SignalError


def values(spec):
    """What the window returns when the user presses Save without touching anything."""
    result = {}
    for row in spec["rows"]:
        for cell in row.get("cells", [row] if "id" in row else []):
            result[cell["id"]] = cell["value"]
    return result


class WindowsTest(Base):
    def show(self, fn, *args, edit=None, cancel=False):
        def ask(spec):
            self.spec = spec
            return None if cancel else {**values(spec), **(edit or {})}

        with mock.patch.object(windows, "ask", ask):
            return fn(self.core, *args)

    def test_saving_without_changes_keeps_the_defaults(self):
        before = self.core.prefs.load()
        self.assertTrue(self.show(windows.settings))
        self.assertEqual({**self.core.prefs.load(), "chats": {}}, before)

    def test_a_suggestion_is_marked_and_saved_only_with_the_users_click(self):
        change = {"chat": "dev", "persona": "short and technical", "add_rule": "No prices"}
        self.assertFalse(self.show(windows.settings, change, cancel=True))
        self.assertTrue(self.core.prefs.guide("G1=")["persona"].startswith("Natural"))
        self.assertEqual([r["label"] for r in self.spec["rows"] if r.get("changed")],
                         ["Dev", "My rules, one per line. Start with [Chat name] for one chat only"])
        self.show(windows.settings, change)
        self.assertTrue(self.core.prefs.guide("G1=")["persona"].startswith("Short and technical"))
        self.assertEqual(self.core.prefs.guide("G1=")["user_rules"], ["No prices"])
        self.assertNotIn("user_rules", self.core.prefs.guide("G2="))
        self.show(windows.settings)  # opening it again loses nothing
        self.assertEqual(self.core.prefs.guide("G1=")["user_rules"], ["No prices"])

    def test_the_user_edits_rules_and_words(self):
        self.show(windows.settings, edit={"rules": "[fun] English only\n[x] odd\n\nBe kind", "blocked": "Falcon\n",
                                          "notice_on": False, "notice": "", "replies:G2=": "Ask first"})
        saved = self.core.prefs.load()
        self.assertEqual(saved["rules"], [{"text": "English only", "chat": "G2="}, {"text": "[x] odd"}, {"text": "Be kind"}])
        self.assertEqual((saved["blocked"], saved["notice_on"], saved["notice"]), (["Falcon"], False, windows.P.NOTICE))
        self.assertEqual(self.core.prefs.chat("G2=")["replies"], "Ask first")

    def test_templates(self):
        self.show(windows.settings, {"template_name": "Weekly", "template_text": "**Week 1**\n\u2022 done", "style": "weekly"})
        self.assertEqual(self.core.prefs.guide("G2=")["template_example"], "**Week 1**\n\u2022 done")
        self.show(windows.settings, edit={"template:Weekly": ""})
        self.assertEqual(self.core.prefs.guide("G2=")["style"], "Auto")

    def test_settings_of_an_unticked_chat_are_kept(self):
        self.show(windows.settings, {"chat": "Fun", "persona": "Friendly", "add_rule": "x"})
        self.core.select_groups(["G1="])
        self.show(windows.settings)
        self.core.select_groups(["G1=", "G2="])
        guide = self.core.prefs.guide("G2=")
        self.assertTrue(guide["persona"].startswith("Friendly") and guide["user_rules"] == ["x"])

    def test_wrong_suggestions_say_what_is_possible(self):
        for change, message in (({"persona": "Pirate"}, "Natural, Professional"), ({"chat": "Nope", "emoji": "None"}, "Dev, Fun")):
            with self.subTest(change), self.assertRaisesRegex(Err, message):
                self.show(windows.settings, change)

    def test_people(self):
        self.show(windows.people, [{"name": "Lan Tran", "call_them": "ch\u1ecb Lan", "call_yourself": "em"},
                                   {"name": "Zo\u00eb", "chat": "Dev", "call_them": "Zo\u00eb", "call_yourself": "I"}])
        self.assertEqual(self.core.prefs.address("u2", "G2="), {"call": "ch\u1ecb Lan", "self": "em"})
        self.assertEqual((self.core.prefs.address("u3", "G1=") or {}).get("call"), "Zo\u00eb")
        self.assertIsNone(self.core.prefs.address("u3", "G2="))
        self.show(windows.people, edit={"call:0": "", "self:0": ""})
        self.assertIsNone(self.core.prefs.address("u2", "G2="))
        with self.assertRaisesRegex(Err, "several members"):
            self.show(windows.people, [{"name": "Lan", "call_them": "a", "call_yourself": "b"}])

    def test_approving_in_the_window(self):
        held = self.core.command("updateGroup", {"groupId": "G1=", "name": "New"})
        self.assertFalse(self.show(windows.approve, held["id"], cancel=True))
        with self.assertRaisesRegex(Err, "not waiting"):
            self.show(windows.approve, held["id"])
        held = self.core.command("updateGroup", {"groupId": "G1=", "name": "New"})
        self.assertTrue(self.show(windows.approve, held["id"]))
        self.assertEqual(len(self.sent("updateGroup")), 1)

    @unittest.skipUnless(sys.platform == "darwin", "macOS only")
    def test_the_real_window_returns_what_was_filled_in(self):
        self.show(windows.settings, {"custom_persona": '"; quit(); // \u0110\u1eb7ng'}, cancel=True)
        png = os.path.join(self.home, "w.png")
        script = os.path.join(os.path.dirname(windows.__file__), "form_window.js")
        steps = {"replies:G2=": "Ask first", "rules": "a\nb", "notice_on": False}
        done = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", script, json.dumps(self.spec), png,
                               json.dumps(steps)], capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout), {**values(self.spec), **steps})


if __name__ == "__main__":
    unittest.main()
