"""Print one line per new message, so that Claude Code (Monitor) is woken up.

Only the message id and chat name are printed, never the content. Nothing is marked
delivered: the agent fetches the content with signal_wait_for_messages.
"""
import time

from signal_core import Signal


def main():
    signal = Signal()
    signal.ensure_listener()
    seen = set()
    while True:
        for message_id, chat_name in signal.pending():
            if message_id not in seen:
                seen.add(message_id)
                print(f"New Signal message {message_id} in chat {chat_name!r}", flush=True)
        time.sleep(1)


if __name__ == "__main__":
    main()
