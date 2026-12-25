import os, subprocess, tempfile, time, unittest

RUN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "plugins", "signal", "run.sh")


class BootstrapTest(unittest.TestCase):
    """run.sh installs what is missing, with a fake brew so nothing real is installed."""

    def setUp(self):
        self.home = tempfile.mkdtemp(dir="/tmp")
        self.bin = os.path.join(self.home, "bin")
        os.mkdir(self.bin)
        self.log = os.path.join(self.home, "calls")

    def tool(self, name, body=""):
        path = os.path.join(self.bin, name)
        with open(path, "w") as f:
            f.write(f'#!/bin/sh\necho "{name} $*" >> "{self.log}"\n{body}\n')
        os.chmod(path, 0o755)

    def fake_brew(self):
        # "Installs" each formula by creating an executable of that name.
        self.tool("brew", f'shift; echo noisy; for f in "$@"; do printf "#!/bin/sh\\necho $f \\"\\$@\\" >> {self.log}\\n"'
                          f' > "{self.bin}/$f"; chmod +x "{self.bin}/$f"; done')

    def run_plugin(self, **extra):
        env = {"PATH": f"{self.bin}:/usr/bin:/bin", "HOME": self.home, "SIGNAL_HOME": self.home,
               "SIGNAL_EXTRA_PATH": "", **extra}
        return subprocess.run(["/bin/sh", RUN], env=env, capture_output=True, text=True, timeout=30)

    def calls(self, expect=""):
        for _ in range(50):
            text = open(self.log).read() if os.path.exists(self.log) else ""
            if expect in text:
                return text
            time.sleep(0.1)
        return text

    def test_installs_missing_tools_and_keeps_stdout_clean(self):
        self.fake_brew()
        result = self.run_plugin()
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)
        calls = self.calls("brew install signal-cli qrencode")
        self.assertIn("brew install uv", calls)
        self.assertIn("brew install signal-cli qrencode", calls)
        self.assertIn("uv run", self.calls("uv run"))

    def test_nothing_is_installed_when_tools_exist(self):
        for name in ("brew", "uv", "signal-cli", "qrencode"):
            self.tool(name)
        self.run_plugin()
        time.sleep(0.3)
        self.assertNotIn("brew", self.calls())

    def test_auto_install_can_be_turned_off(self):
        self.fake_brew()
        self.tool("uv")
        self.run_plugin(SIGNAL_NO_AUTO_INSTALL="1")
        time.sleep(0.3)
        self.assertNotIn("brew", self.calls())

    def test_without_homebrew_it_explains(self):
        result = self.run_plugin()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("https://brew.sh", result.stderr)


if __name__ == "__main__":
    unittest.main()
