import os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins", "signal", "server"))
sys.path.insert(0, os.path.dirname(__file__))
import signal_core
from fake_daemon import FakeDaemon, envelope


class SeenTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(dir="/tmp")
        self.daemon = FakeDaemon(os.path.join(self.home, "sig.sock"))
        self.core = signal_core.Signal(home=self.home, account="+84900000000")
        self.core.select_groups(["G1="])

    def tearDown(self):
        self.daemon.close()

    def reactions(self):
        return [(p["targetTimestamp"], p["targetAuthor"], p["emoji"])
                for m, p in self.daemon.calls if m == "sendReaction"]

    def test_every_message_handed_to_the_agent_is_marked_seen_once(self):
        self.core.ingest(envelope(ts=1))
        self.core.ingest(envelope(ts=2, sender="u3"))
        self.core.ingest(envelope(ts=3, tag=False))  # not for the user: no reaction
        got = self.core.wait(0)
        self.assertEqual([m["seen_reaction"] for m in got], [True, True])
        self.assertEqual(self.core.wait(0), [])
        self.assertEqual(self.reactions(), [(1, "u2", "👀"), (2, "u3", "👀")])

    def test_watching_or_reading_history_does_not_mark_seen(self):
        self.core.ingest(envelope(ts=1))
        self.core.pending()
        self.core.history("G1=")
        self.assertEqual(self.reactions(), [])

    def test_message_is_still_delivered_when_the_reaction_fails(self):
        self.core.ingest(envelope(ts=1))

        def fail(*args):
            raise signal_core.SignalError("offline")

        self.core.react = fail
        [message] = self.core.wait(0)
        self.assertEqual((message["message_id"], message["seen_reaction"]), ("1:u2", False))


if __name__ == "__main__":
    unittest.main()
