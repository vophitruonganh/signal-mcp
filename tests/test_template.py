import os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins", "signal", "server"))
sys.path.insert(0, os.path.dirname(__file__))
import signal_core
from fake_daemon import FakeDaemon


class TemplateTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(dir="/tmp")
        self.daemon = FakeDaemon(os.path.join(self.home, "sig.sock"))
        self.core = signal_core.Signal(home=self.home, account="+84900000000")
        self.core.select_groups(["G1="])
        self.path = os.path.join(self.home, "template.txt")

    def tearDown(self):
        self.daemon.close()

    def sent(self, text):
        self.core.send("G1=", text)
        return self.daemon.calls[-1][1]["message"]

    def write(self, template):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(template)

    def test_default_file_is_created_with_the_ai_label(self):
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(f.read(), "{message}\n\n" + signal_core.LABEL + "\n")
        self.assertEqual(self.sent("hi\n"), "hi\n\n" + signal_core.LABEL)

    def test_user_edit_applies_to_the_next_message(self):
        self.write("Hello team,\n{message}\n-- Sam {not a field}\n")
        self.assertEqual(self.sent("done {x}"), "Hello team,\ndone {x}\n-- Sam {not a field}")

    def test_the_user_file_is_never_overwritten(self):
        self.write("{message}")
        signal_core.Signal(home=self.home, account="+84900000000")
        self.assertEqual(self.sent("plain"), "plain")

    def test_template_without_placeholder_is_refused(self):
        self.write("only a signature")
        calls = len(self.daemon.calls)
        with self.assertRaisesRegex(signal_core.SignalError, "{message}"):
            self.core.send("G1=", "important")
        self.assertNotIn("send", [m for m, _ in self.daemon.calls[calls:]])

    def test_deleted_file_falls_back_to_the_default(self):
        os.remove(self.path)
        self.assertTrue(self.sent("hi").endswith(signal_core.LABEL))


if __name__ == "__main__":
    unittest.main()
