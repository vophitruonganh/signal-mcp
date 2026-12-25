#!/bin/sh
# Installs Signal MCP on a Mac: curl -fsSL https://raw.githubusercontent.com/vophitruonganh/signal-mcp/main/install.sh | sh
# Needs no Homebrew, git, Python, Java or claude command. Run it again to update.
set -u

SOURCE="${SIGNAL_MCP_SOURCE:-https://github.com/vophitruonganh/signal-mcp/archive/refs/heads/main.tar.gz}"

say() { printf '\n\033[1m%s\033[0m\n' "$*"; }
fail() { printf '\n%s\n' "$*" >&2; exit 1; }

# The claude command, also when only the Claude app is installed: the app carries its own copy.
find_claude() {
    command -v claude && return
    ls -t "$HOME/Library/Application Support/Claude/claude-code"/*/claude.app/Contents/MacOS/claude \
        "$HOME/Library/Application Support/Claude/claude-code"/*/*/claude.app/Contents/MacOS/claude 2>/dev/null | head -1
}

add_to_claude_code() {
    "$1" plugin marketplace add "$app" && "$1" plugin marketplace update signal-tools &&
        "$1" plugin install signal@signal-tools && "$1" plugin update signal@signal-tools
}

# Without any claude command, add the server to the Claude app's own settings, keeping everything else there.
add_to_claude_app() {
    uv run --quiet --no-project --python ">=3.10" python - "$app/plugins/signal/run.sh" <<'PY'
import json, os, shutil, sys
path = os.path.expanduser("~/Library/Application Support/Claude/claude_desktop_config.json")
os.makedirs(os.path.dirname(path), exist_ok=True)
config = {}
if os.path.exists(path) and os.path.getsize(path):
    with open(path, encoding="utf-8") as f:
        config = json.load(f)
    shutil.copy2(path, path + ".before-signal-mcp")
config.setdefault("mcpServers", {})["signal"] = {"command": "sh", "args": [sys.argv[1]]}
with open(path + ".new", "w", encoding="utf-8") as f:
    json.dump(config, f, indent=2, ensure_ascii=False)
os.replace(path + ".new", path)
PY
}

add_to_codex() { codex plugin marketplace add "$app" && codex plugin add signal@signal-tools; }

add_to_antigravity() {
    target="$HOME/.gemini/config/plugins/signal"
    mkdir -p "$(dirname "$target")" && rm -rf "$target" && cp -R "$app/plugins/signal" "$target"
}

# register NAME COMMAND...: run it quietly, and show its output only when it fails
register() {
    name=$1; shift
    if "$@" >"$state/register.log" 2>&1; then
        echo "  Added to $name"; added="$added$name "
    else
        echo "  Could not add to $name:"; tail -5 "$state/register.log"
    fi
}

main() {
    [ "$(uname -s)" = Darwin ] || fail "Signal MCP currently supports macOS only."
    state="${SIGNAL_HOME:-$HOME/.signal-mcp}"; app="$state/app"; added=""
    mkdir -p "$state" && chmod 700 "$state" || fail "Cannot create $state."
    PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$state/tools/bin"; export PATH
    xcode-select -p >/dev/null 2>&1 || export UV_PYTHON_PREFERENCE=only-managed

    say "1/4  Downloading Signal MCP"
    rm -rf "$app.new" && mkdir -p "$app.new"
    curl -fsSL --retry 3 "$SOURCE" | tar xz -C "$app.new" --strip-components 1
    [ -f "$app.new/plugins/signal/run.sh" ] || fail "The download failed. Check your internet connection and try again."
    rm -rf "$app" && mv "$app.new" "$app"

    say "2/4  Downloading the Signal connector (about 60 MB, only the first time)"
    for tool in uv signal-cli; do
        command -v $tool >/dev/null 2>&1 || sh "$app/plugins/signal/deps.sh" $tool ||
            fail "Downloading $tool failed. Check your internet connection and run the same command again."
    done

    say "3/4  Adding it to your apps"
    claude=$(find_claude)
    if [ -n "$claude" ]; then
        register "Claude" add_to_claude_code "$claude"
    elif [ -d /Applications/Claude.app ] || [ -d "$HOME/Applications/Claude.app" ]; then
        register "Claude" add_to_claude_app
    fi
    command -v codex >/dev/null 2>&1 && register "Codex" add_to_codex
    [ -d /Applications/Antigravity.app ] && register "Antigravity" add_to_antigravity
    [ -n "$added" ] || fail "No app was set up. Install Claude from https://claude.ai/download, open it once, then run the same command again."

    [ -z "${SIGNAL_MCP_NO_WINDOW:-}" ] || return 0
    if [ -s "$state/config.json" ]; then
        say "Updated. Your Signal chats are unchanged. Quit and reopen your app."; return 0
    fi
    say "4/4  Connecting your Signal"
    echo "  A window opens. Scan the code with your phone, then tick your chats."
    if [ -t 1 ]; then
        sh "$app/plugins/signal/run.sh" choose || fail "Not finished yet. Run the same command again to continue."
        say "Done. Quit and reopen your app, then type: watch Signal"
    else
        # Run by an AI agent or a script: do not hold it while the person scans and picks.
        nohup sh "$app/plugins/signal/run.sh" choose >"$state/setup.log" 2>&1 &
        say "Installed. The setup window is opening on the screen."
        echo "  Only the person can finish it: scan the QR code, then tick chats and press Save."
        echo "  Then quit and reopen the app. If the window was closed, run the same command again."
    fi
}

main </dev/null
