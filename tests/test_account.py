import json, os, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins", "signal", "server"))
import signal_core


class AccountTest(unittest.TestCase):
    """While the daemon runs, `signal-cli listAccounts` blocks on its lock, so it must not be needed."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(dir="/tmp")
        data = os.path.join(self.tmp, "signal-cli", "data")
        os.makedirs(data)
        with open(os.path.join(data, "accounts.json"), "w") as f:
            json.dump({"accounts": [{"number": "+84900000001", "uuid": "my-uuid", "path": "1"}], "version": 2}, f)
        patcher = mock.patch.dict(os.environ, {"XDG_DATA_HOME": self.tmp})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_identity_comes_from_the_accounts_file(self):
        core = signal_core.Signal(home=self.tmp, signal_cli="/nonexistent/signal-cli")
        core.call = lambda *a: self.fail("no daemon call expected")
        self.assertEqual((core.account(), core.me()), ("+84900000001", "my-uuid"))


if __name__ == "__main__":
    unittest.main()
