"""The user picks which groups and people the agent may work with.

In a terminal: python3 choose.py. In a window (macOS): choose.py --window, opened by signal_choose_chats.
"""
import json
import subprocess
import sys
from pathlib import Path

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
    signal.ensure_listener()  # keep storing messages that arrive while connected
    if "--window" in sys.argv:
        return window(signal)
    selected = signal.selected()
    pick("groups", [(g["id"], g["name"]) for g in signal.list_groups()], selected, signal.select_groups)
    pick("contacts", [(c["id"], c["name"]) for c in signal.contacts()], selected, signal.select_contacts)


if __name__ == "__main__":
    try:
        main()
    except (SignalError, ValueError, EOFError) as e:
        sys.exit(f"Nothing more was changed: {e}")
