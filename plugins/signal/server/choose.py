"""The user picks which groups and people the agent may work with.

In a terminal: choose.py. In a window (macOS): choose.py --window, opened by signal_choose_chats and by
the installer. The window version links Signal first if needed.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

import windows
from signal_core import Signal, SignalError


def pick(title, entries, selected, save):
    if not entries:
        print(f"\nNo {title} found.")
        return
    print(f"\n{title.capitalize()} (* = selected):")
    for number, (entry_id, name) in enumerate(entries, 1):
        print(f"  {number:3}. {'*' if entry_id in selected else ' '} {name}")
    answer = input("Numbers separated by commas, 'none' to clear, Enter to keep: ").strip()
    if not answer:
        return
    numbers = [] if answer == "none" else [int(part) for part in answer.split(",")]
    if any(not 1 <= n <= len(entries) for n in numbers):
        raise ValueError("number out of range")
    print("Selected:", ", ".join(save([entries[n - 1][0] for n in numbers])) or "nothing")


def link(signal):
    """Show Signal's QR code until the user's phone scans it. The code never reaches the agent or a log."""
    for _ in range(10):  # each code is valid for about a minute
        started = time.time()
        linking = subprocess.Popen([signal.signal_cli, "link", "-n", "Signal MCP"], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        seen, uri = [], None
        for line in linking.stdout:
            if line.startswith("sgnl://"):
                uri = line
                break
            seen.append(line)
        if not uri:
            raise SignalError("Signal did not provide a code: " + "".join(seen).strip()[-200:])
        shown = subprocess.Popen(["osascript", "-l", "JavaScript", str(Path(__file__).with_name("link_window.js"))],
                                 stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        try:
            shown.stdin.write(uri)
            shown.stdin.close()
            while linking.poll() is None:
                if shown.poll() is not None:
                    raise SignalError("Signal was not connected: " + (shown.stderr.read().strip() or "cancelled."))
                time.sleep(0.2)
        finally:
            for process in (shown, linking):
                if process.poll() is None:
                    process.terminate()
                process.wait()
        if signal.linked():
            return
        if time.time() - started < 20:
            raise SignalError("Signal was not connected: " + linking.stdout.read().strip()[-200:])
    raise SignalError("The code was not scanned in time.")


def wait_for_chats(signal):
    """Right after linking, the phone needs a moment to send the list of groups and people."""
    before = 0
    for _ in range(30):
        found = len(signal.list_groups()) + len(signal.contacts())
        if found and found == before:
            return
        before = found
        time.sleep(3)


def window(signal):
    """Checkbox window. Names come from other people, so they are passed as data, never as script."""
    selected = signal.selected()
    entries = [(g["id"], g["name"], True) for g in signal.list_groups()]
    entries += [(c["id"], c["name"], False) for c in signal.contacts()]
    if not entries:
        raise SignalError("No groups or contacts found yet. Try again in a minute.")
    shown = [{"name": name, "group": group, "on": i in selected} for i, name, group in entries]
    done = subprocess.run(["osascript", "-l", "JavaScript", str(Path(__file__).with_name("choose_window.js")),
                           json.dumps(shown)], capture_output=True, text=True)
    if done.returncode:
        raise SignalError(f"The window could not open: {done.stderr.strip()}")
    if done.stdout.strip() == "CANCELLED":
        return
    picked = [entries[n] for n in json.loads(done.stdout)]
    signal.select_groups([i for i, _, group in picked if group])
    signal.select_contacts([i for i, _, group in picked if not group])


def main():
    signal = Signal()
    new = "--window" in sys.argv and not signal.linked()
    if new:
        link(signal)
    signal.ensure_listener()  # keep storing messages that arrive while connected
    if new:
        wait_for_chats(signal)
    if "--window" in sys.argv:
        window(signal)
        if signal.selected() and not signal.prefs.exists():  # first setup: everything has a default, Save is enough
            windows.settings(signal)
        return
    selected = signal.selected()
    pick("groups", [(g["id"], g["name"]) for g in signal.list_groups()], selected, signal.select_groups)
    pick("contacts", [(c["id"], c["name"]) for c in signal.contacts()], selected, signal.select_contacts)


if __name__ == "__main__":
    try:
        main()
    except (SignalError, ValueError, EOFError) as e:
        sys.exit(f"Nothing more was changed: {e}")
