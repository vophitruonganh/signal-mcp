#!/bin/sh
# Run by the user: links this computer to their Signal account and shows the QR code to scan.
PATH="$PATH:/opt/homebrew/bin:/usr/local/bin"

for tool in signal-cli qrencode; do
    command -v "$tool" >/dev/null 2>&1 || {
        echo "$tool is not installed yet (see ~/.signal-mcp/install.log), or run: brew install signal-cli qrencode" >&2
        exit 1
    }
done

echo "Waiting for the QR code. Then on your phone: Signal > Settings > Linked devices. Do not share it."
signal-cli link -n claude-bot | while IFS= read -r line; do
    case "$line" in
        sgnl://*) qrencode -t ANSIUTF8 "$line" ;;
        *) printf '%s\n' "$line" ;;
    esac
done
