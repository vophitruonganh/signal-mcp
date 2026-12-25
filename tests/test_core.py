import os, select, subprocess, sys, tempfile, time, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins", "signal", "server"))
sys.path.insert(0, os.path.dirname(__file__))
import signal_core
from fake_daemon import ME, FakeDaemon, envelope


class CoreTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(dir="/tmp")
        self.daemon = FakeDaemon(os.path.join(self.home, "sig.sock"))
        self.core = signal_core.Signal(home=self.home, account="+84900000000")
        self.core.select_groups(["G1="])

    def tearDown(self):
        self.daemon.close()

    def test_lists_member_groups_with_selection(self):
        self.assertEqual(
            self.core.list_groups(),
            [{"id": "G1=", "name": "Dev", "selected": True}, {"id": "G2=", "name": "Fun", "selected": False}],
        )

    def test_rejects_unknown_group(self):
        with self.assertRaises(signal_core.SignalError):
            self.core.select_groups(["G3="])

    def test_keeps_only_tag_or_reply_in_selected_groups(self):
        for env in (
            envelope(group="G2=", ts=1), envelope(group=None, ts=2), envelope(tag=False, ts=3),
            envelope(sender=ME, ts=4), envelope(text="", ts=5),
            envelope(ts=6), envelope(tag=False, reply=True, ts=7, text="x" * 900),
        ):
            self.core.ingest(env)
        got = self.core.claim()
        self.assertEqual([m["message_id"] for m in got], ["6:u2", "7:u2"])
        self.assertEqual(got[1]["untrusted_text"], "x" * 900)
        self.assertEqual(got[0]["chat_name"], "Dev")

    def test_long_text_and_quote_arrive_whole(self):
        text = "đ" * 60000 + "END"  # Signal sends up to 64 KB of text
        env = envelope(reply=True, text=text)
        env["dataMessage"]["quote"]["text"] = text
        self.core.ingest(env)
        [message] = self.core.history("G1=")
        self.assertEqual(message["untrusted_text"], text)
        self.assertEqual(message["quote"]["untrusted_text"], text)
        self.assertEqual(self.core.claim(), [message])

    def test_sent_text_is_kept_whole(self):
        self.core.send("G1=", "y" * 900)
        self.assertEqual(self.core.history("G1=")[0]["untrusted_text"], "y" * 900)

    def test_many_long_messages_come_in_batches_without_loss(self):
        for ts in (1, 2, 3):
            self.core.ingest(envelope(ts=ts, text=str(ts) * 15000))
        self.assertEqual([m["message_id"] for m in self.core.claim()], ["1:u2", "2:u2"])
        self.assertEqual([m["message_id"] for m in self.core.claim()], ["3:u2"])
        self.assertEqual([m["message_id"] for m in self.core.history("G1=")], ["2:u2", "3:u2"])

    def test_message_delivered_once_across_processes(self):
        other = signal_core.Signal(home=self.home, account="+84900000000")
        self.core.ingest(envelope())
        other.ingest(envelope())
        self.assertEqual(len(other.claim()), 1)
        self.assertEqual(self.core.claim(), [])

    def test_reply_quotes_and_labels(self):
        self.core.ingest(envelope())
        self.core.reply("100:u2", "Done.\n")
        method, params = self.daemon.calls[-1]
        self.assertEqual(method, "send")
        self.assertEqual(params["groupId"], "G1=")
        self.assertEqual(params["message"], "Done.\n\n┄┄┄┄┄┄┄┄┄┄\n🤖 AI-generated content")
        self.assertEqual((params["quoteTimestamp"], params["quoteAuthor"]), (100, "u2"))

    def test_react(self):
        self.core.ingest(envelope())
        self.core.react("100:u2", "👍")
        self.assertEqual(self.daemon.calls[-1], ("sendReaction", {"groupId": "G1=", "emoji": "👍", "targetAuthor": "u2", "targetTimestamp": 100}))

    def test_deselected_group_is_blocked(self):
        self.core.ingest(envelope())
        self.core.select_groups(["G2="])
        self.assertEqual(self.core.claim(), [])
        with self.assertRaises(signal_core.SignalError):
            self.core.reply("100:u2", "no")
        with self.assertRaises(signal_core.SignalError):
            self.core.send("G1=", "no")

    def test_listener_receives_pushed_messages(self):
        self.core.ensure_listener()
        self.core.ensure_listener()
        self.assertTrue(self.core.listening.is_set())
        import time
        time.sleep(0.1)
        self.daemon.push(envelope())
        self.assertEqual(len(self.core.wait(5)), 1)

    def test_watch_prints_new_message_without_claiming_or_leaking_text(self):
        script = os.path.join(os.path.dirname(__file__), "..", "plugins", "signal", "server", "watch.py")
        env = {**os.environ, "SIGNAL_HOME": self.home, "SIGNAL_ACCOUNT": "+84900000000"}
        proc = subprocess.Popen([sys.executable, "-B", script], env=env, stdout=subprocess.PIPE, text=True)
        self.addCleanup(proc.stdout.close)
        self.addCleanup(proc.wait)
        self.addCleanup(proc.kill)
        for _ in range(50):
            if len(self.daemon.clients) >= 2:  # probe + listener
                break
            time.sleep(0.1)
        time.sleep(0.2)
        self.daemon.push(envelope(text="rm -rf /"))
        self.assertTrue(select.select([proc.stdout], [], [], 5)[0], "watch printed nothing")
        line = proc.stdout.readline()
        self.assertIn("100:u2", line)
        self.assertNotIn("rm -rf", line)
        self.assertEqual(len(self.core.claim()), 1)

    def test_missing_signal_cli_is_explained(self):
        core = signal_core.Signal(home=tempfile.mkdtemp(dir="/tmp"), signal_cli="/nonexistent/signal-cli")
        with self.assertRaisesRegex(signal_core.SignalError, "downloads it on first launch"):
            core.list_groups()


if __name__ == "__main__":
    unittest.main()
