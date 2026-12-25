import os, subprocess, tempfile, time, unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RUN = os.path.join(ROOT, "plugins", "signal", "run.sh")
DEPS = os.path.join(ROOT, "plugins", "signal", "deps.sh")


class BootstrapTest(unittest.TestCase):
    """run.sh downloads what is missing, with a fake downloader so nothing is fetched."""

    def setUp(self):
        self.home = tempfile.mkdtemp(dir="/tmp")
        self.bin = os.path.join(self.home, "bin")
        os.mkdir(self.bin)
        self.log = os.path.join(self.home, "calls")
        self.deps = os.path.join(self.home, "deps.sh")
        # "Downloads" a tool by creating an executable of that name where the real script puts it.
        with open(self.deps, "w") as f:
            f.write(f'echo "deps $1" >> "{self.log}"\nmkdir -p "{self.home}/tools/bin"\n'
                    f'printf "#!/bin/sh\\necho $1 \\"\\$@\\" >> {self.log}\\n" > "{self.home}/tools/bin/$1"\n'
                    f'chmod +x "{self.home}/tools/bin/$1"\necho noisy >&2\n')

    def tool(self, name):
        path = os.path.join(self.bin, name)
        with open(path, "w") as f:
            f.write(f'#!/bin/sh\necho "{name} $*" >> "{self.log}"\n')
        os.chmod(path, 0o755)

    def run_plugin(self, *args, **extra):
        env = {"PATH": f"{self.bin}:/usr/bin:/bin", "HOME": self.home, "SIGNAL_HOME": self.home,
               "SIGNAL_EXTRA_PATH": "", "SIGNAL_DEPS": self.deps, **extra}
        return subprocess.run(["/bin/sh", RUN, *args], env=env, capture_output=True, text=True, timeout=20)

    def calls(self, expect=""):
        for _ in range(50):
            text = open(self.log).read() if os.path.exists(self.log) else ""
            if expect in text:
                return text
            time.sleep(0.1)
        return text

    def test_downloads_missing_tools_and_keeps_stdout_clean(self):
        result = self.run_plugin()
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)
        calls = self.calls("deps signal-cli")
        self.assertIn("deps uv", calls)
        self.assertIn("deps signal-cli", calls)
        self.assertIn("uv run", self.calls("uv run"))

    def test_nothing_is_downloaded_when_tools_exist(self):
        self.tool("uv")
        self.tool("signal-cli")
        self.run_plugin()
        time.sleep(0.3)
        self.assertNotIn("deps", self.calls())

    def test_downloading_can_be_turned_off(self):
        self.tool("uv")
        self.run_plugin(SIGNAL_NO_AUTO_INSTALL="1")
        time.sleep(0.3)
        self.assertNotIn("deps", self.calls())

    def test_a_failed_download_of_uv_explains(self):
        with open(self.deps, "w") as f:
            f.write("exit 1\n")
        result = self.run_plugin()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("https://docs.astral.sh/uv/", result.stderr)

    def test_choose_mode_opens_the_setup_window(self):
        self.tool("uv")
        self.run_plugin("choose")
        calls = self.calls("choose.py")
        self.assertIn("deps signal-cli", calls)
        self.assertRegex(calls, r"uv run .*choose\.py --window")


class InstallerTest(unittest.TestCase):
    """install.sh from a local archive, with stand-ins for every app and no window."""

    def install(self, **extra):
        home = tempfile.mkdtemp(dir="/tmp")
        stubs = os.path.join(home, "bin")
        os.mkdir(stubs)
        log = os.path.join(home, "calls")
        for name in ("claude", "codex", "uv", "signal-cli"):
            with open(os.path.join(stubs, name), "w") as f:
                f.write(f'#!/bin/sh\necho "{name} $*" >> "{log}"\n')
            os.chmod(os.path.join(stubs, name), 0o755)
        archive = os.path.join(home, "src.tar.gz")
        subprocess.run(["tar", "czf", archive, "--exclude", ".git", "--exclude", "__pycache__",
                        "-C", os.path.dirname(os.path.abspath(ROOT)), os.path.basename(os.path.abspath(ROOT))], check=True)
        env = {"PATH": f"{stubs}:/usr/bin:/bin", "HOME": home, "SIGNAL_HOME": os.path.join(home, "state"),
               "SIGNAL_MCP_SOURCE": "file://" + archive, **extra}
        result = subprocess.run(["/bin/sh", os.path.join(ROOT, "install.sh")], env=env, capture_output=True,
                                text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return home, log, result.stdout

    def test_installs_for_the_apps_that_exist(self):
        home, log, _ = self.install(SIGNAL_MCP_NO_WINDOW="1")
        with open(log) as f:
            calls = f.read()
        self.assertIn(f"claude plugin marketplace add {home}/state/app", calls)
        self.assertIn("claude plugin install signal@signal-tools", calls)
        self.assertIn("codex plugin add signal@signal-tools", calls)
        self.assertTrue(os.path.isfile(os.path.join(home, "state", "app", "plugins", "signal", "run.sh")))

    def test_without_a_terminal_it_opens_the_window_and_returns(self):
        home, log, output = self.install()  # this is how an AI agent runs it
        self.assertIn("Only the person can finish it", output)
        for _ in range(50):
            with open(log) as f:
                if "choose.py --window" in f.read():
                    return
            time.sleep(0.1)
        self.fail("the setup window was not started")


if __name__ == "__main__":
    unittest.main()
