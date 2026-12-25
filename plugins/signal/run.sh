#!/bin/sh
# Starts the MCP server, downloading missing tools first. stdout belongs to MCP: log to stderr only.
# "run.sh choose" opens the setup window instead: link Signal if needed, then pick chats.

here=$(cd "$(dirname "$0")" && pwd)
state="${SIGNAL_HOME:-$HOME/.signal-mcp}"
mkdir -p "$state" && chmod 700 "$state"

# macOS GUI apps usually do not have Homebrew on PATH.
PATH="$PATH${SIGNAL_EXTRA_PATH-:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin}:$state/tools/bin"
export PATH

has() { command -v "$1" >/dev/null 2>&1; }
deps="${SIGNAL_DEPS:-$here/deps.sh}"

# uv is small and needed to start at all, so wait for it.
if ! has uv; then
    if [ -n "$SIGNAL_NO_AUTO_INSTALL" ] || ! sh "$deps" uv; then
        echo "signal plugin: uv is missing and could not be downloaded. See https://docs.astral.sh/uv/" >&2
        exit 1
    fi
fi

# On a new Mac, /usr/bin/python3 only asks to install developer tools. Let uv bring its own Python.
xcode-select -p >/dev/null 2>&1 || export UV_PYTHON_PREFERENCE=only-managed

if [ "$1" = choose ]; then
    has signal-cli || sh "$deps" signal-cli || exit 1
    exec uv run --quiet --no-project --python ">=3.10" "$here/server/choose.py" --window
fi

# signal-cli takes longer: download it in the background so the app does not time out.
if ! has signal-cli && [ -z "$SIGNAL_NO_AUTO_INSTALL" ]; then
    lock="$state/install.lock"
    find "$lock" -maxdepth 0 -mmin +60 -exec rmdir {} \; 2>/dev/null  # left over from a killed install
    if mkdir "$lock" 2>/dev/null; then
        (
            trap 'rmdir "$lock"' EXIT
            sh "$deps" signal-cli && echo "signal-cli is ready"
        ) </dev/null >>"$state/install.log" 2>&1 &
    fi
fi

exec uv run --quiet --script "$here/server/server.py"
