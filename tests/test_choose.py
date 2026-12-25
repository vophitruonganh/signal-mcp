import json, os, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins", "signal", "server"))
sys.path.insert(0, os.path.dirname(__file__))
import choose
import signal_core
from fake_daemon import FakeDaemon

FAKE = """#!/bin/sh
printf '%s\\n' "$@" > "$SIGNAL_HOME/args"
cat "$SIGNAL_HOME/answer"
"""


class ChooseWindowTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(dir="/tmp")
        self.daemon = FakeDaemon(os.path.join(self.home, "sig.sock"))
        fake = os.path.join(self.home, "osascript")
        with open(fake, "w") as f:
            f.write(FAKE)
        os.chmod(fake, 0o755)
        patch = mock.patch.dict(os.environ, {"SIGNAL_HOME": self.home, "PATH": self.home + ":" + os.environ["PATH"]})
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(self.daemon.close)
        self.core = signal_core.Signal(home=self.home, account="+84900000000")
        self.core.select_groups(["G1="])

    def answer(self, text):
        with open(os.path.join(self.home, "answer"), "w", encoding="utf-8") as f:
            f.write(text)
        choose.window(self.core)

    def chosen(self):
        with open(os.path.join(self.home, "config.json"), encoding="utf-8") as f:
            config = json.load(f)
        return [g["id"] for g in config["groups"]], [c["name"] for c in config["contacts"]]

    def test_groups_and_people_in_one_window(self):
        self.answer("[1,3]\n")
        self.assertEqual(self.chosen(), (["G2="], ["Lan Tran"]))
        with open(os.path.join(self.home, "args"), encoding="utf-8") as f:
            shown = json.loads(f.read().splitlines()[-1])
        self.assertEqual(shown[:2], [{"name": "Dev", "group": True, "on": True},
                                     {"name": "Fun", "group": True, "on": False}])

    def test_cancel_keeps_the_choice(self):
        self.answer("CANCELLED\n")
        self.assertEqual(self.chosen()[0], ["G1="])

    def test_ok_with_nothing_picked_clears_it(self):
        self.answer("[]\n")
        self.assertEqual(self.chosen(), ([], []))

    def test_linking_shows_the_code_until_the_phone_scans_it(self):
        cli = os.path.join(self.home, "signal-cli")
        with open(cli, "w") as f:
            f.write('#!/bin/sh\necho "sgnl://linkdevice?uuid=x"\nsleep 1\n')
        with open(os.path.join(self.home, "osascript"), "w") as f:
            f.write(f'#!/bin/sh\ncat > "{self.home}/shown"\nexec sleep 30\n')
        os.chmod(cli, 0o755)
        self.core.signal_cli = cli
        with mock.patch.object(self.core, "linked", return_value=True):
            choose.link(self.core)
        with open(os.path.join(self.home, "shown")) as f:
            self.assertEqual(f.read(), "sgnl://linkdevice?uuid=x\n")

    @unittest.skipUnless(sys.platform == "darwin", "macOS only")
    def test_real_window_draws_ticks_and_searches(self):
        import subprocess
        entries = [{"name": n, "group": n != "Ann", "on": n == "B"} for n in ("A", "B", '"; quit(); //', "Ann")]
        png = os.path.join(self.home, "w.png")
        script = os.path.join(os.path.dirname(choose.__file__), "choose_window.js")
        done = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", script, json.dumps(entries), png,
                               '{"click": [0, 1, 3], "search": "an"}'], capture_output=True, text=True, timeout=30)
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "[0,3]"), done.stderr)
        self.assertGreater(os.path.getsize(png), 1000)


if __name__ == "__main__":
    unittest.main()
