#!/bin/sh
# Starts the MCP server, installing missing tools first. stdout belongs to MCP: log to stderr only.

# macOS GUI apps usually do not have Homebrew on PATH.
PATH="$PATH${SIGNAL_EXTRA_PATH-:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin}"
export PATH

state="${SIGNAL_HOME:-$HOME/.signal-mcp}"
mkdir -p "$state" && chmod 700 "$state"

has() { command -v "$1" >/dev/null 2>&1; }
auto_install() { [ -z "$SIGNAL_NO_AUTO_INSTALL" ] && has brew; }

# uv is needed to start at all, and installs quickly, so wait for it.
if ! has uv && auto_install; then
    echo "signal plugin: installing uv" >&2
    brew install uv >&2
fi

# signal-cli brings Java and takes minutes: install in the background so the app does not time out.
if { ! has signal-cli || ! has qrencode; } && auto_install; then
    lock="$state/install.lock"
    find "$lock" -maxdepth 0 -mmin +60 -exec rmdir {} \; 2>/dev/null  # left over from a killed install
    if mkdir "$lock" 2>/dev/null; then
        echo "signal plugin: installing signal-cli and qrencode, see $state/install.log" >&2
        (
            trap 'rmdir "$lock"' EXIT
            brew install signal-cli qrencode
        ) </dev/null >>"$state/install.log" 2>&1 &
    fi
fi

if ! has uv; then
    echo "signal plugin: uv is missing. Install Homebrew from https://brew.sh, then run: brew install uv signal-cli qrencode" >&2
    exit 1
fi

exec uv run --quiet --script "$(dirname "$0")/server/server.py"
