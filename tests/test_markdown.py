import os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins", "signal", "server"))
sys.path.insert(0, os.path.dirname(__file__))
import signal_core
from fake_daemon import FakeDaemon


class MarkdownTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(dir="/tmp")
        self.daemon = FakeDaemon(os.path.join(self.home, "sig.sock"))
        self.core = signal_core.Signal(home=self.home, account="+84900000000")
        self.core.select_groups(["G1="])
        self.template("{message}")

    def tearDown(self):
        self.daemon.close()

    def template(self, text):
        with open(os.path.join(self.home, "template.txt"), "w", encoding="utf-8") as f:
            f.write(text)

    def sent(self, message, **extra):
        self.core.command("send", {"groupId": "G1=", "message": message, **extra})
        params = self.daemon.calls[-1][1]
        return params["message"], params.get("textStyle", [])

    def test_each_style(self):
        for source, plain, style in (
            ("**bold**", "bold", "BOLD"), ("*it*", "it", "ITALIC"), ("~~no~~", "no", "STRIKETHROUGH"),
            ("`a*b*`", "a*b*", "MONOSPACE"), ("||hidden||", "hidden", "SPOILER"),
            ("```py\nx = 1\n```", "x = 1", "MONOSPACE"),
        ):
            with self.subTest(source):
                self.assertEqual(self.sent(source), (plain, [f"0:{len(plain)}:{style}"]))

    def test_nested_and_offsets_count_utf16_units(self):
        text, styles = self.sent("🤖 **a *b***")
        self.assertEqual(text, "🤖 a b")
        self.assertEqual(sorted(styles), ["3:3:BOLD", "5:1:ITALIC"])  # the emoji counts as two

    def test_ordinary_text_is_left_alone(self):
        for source in ("2 * 3 * 4", "a*b*c", "snake_case_name", "x || y || z", "** not bold **", "one * only",
                       "[link](https://example.com)"):
            with self.subTest(source):
                self.assertEqual(self.sent(source), (source, []))
        self.assertEqual(self.sent(r"\*literal\*"), ("*literal*", []))

    def test_template_markdown_is_converted_too(self):
        self.template("**Update**\n{message}")
        self.assertEqual(self.sent("*ok*"), ("Update\nok", ["0:6:BOLD", "7:2:ITALIC"]))

    def test_mentions_and_given_styles_follow_the_text(self):
        self.template("**Hi** {message}")
        self.core.command("send", {"groupId": "G1=", "message": "**to** X now", "mention": ["7:1:u2"],
                                   "textStyle": "9:3:ITALIC"})
        params = self.daemon.calls[-1][1]
        self.assertEqual(params["message"], "Hi to X now")
        self.assertEqual(params["mention"], ["6:1:u2"])
        self.assertIn("8:3:ITALIC", params["textStyle"])


if __name__ == "__main__":
    unittest.main()
