#!/bin/sh
# Claude Code hook. Runs on every tool call, so it leaves at once when Signal is not involved.
state="${SIGNAL_HOME:-$HOME/.signal-mcp}"
[ -d "$state" ] || exit 0
input=$(cat)
session=$(printf '%s' "$input" | sed -n 's/.*"session_id" *: *"\([A-Za-z0-9_-]*\)".*/\1/p' | head -n 1)
turn="$state/turns/${session:-none}"
prompt=
case "$input" in
    *'"hook_event_name":"UserPromptSubmit"'* | *'"hook_event_name": "UserPromptSubmit"'*) prompt=1 ;;
esac
case "$input" in
    *[Ss]ignal* | *"$state"*) ;;
    *) [ -f "$turn" ] || { [ -n "$prompt" ] && [ -f "$state/waiting" ]; } || exit 0 ;;
esac

# Without Python a typed prompt still ends the lock, and a prompt is never refused.
without_python() {
    if [ -n "$prompt" ]; then
        case "$input" in
            *'<task-notification>'*) ;;
            *) rm -f "$turn" ;;
        esac
        exit 0
    fi
    [ -f "$turn" ] || exit 0
    echo "Signal plugin: cannot check this action. Send any message to continue, or start the Signal server." >&2
    exit 2
}

here=$(cd "$(dirname "$0")" && pwd)
python=$(cat "$state/python" 2>/dev/null)
[ -x "$python" ] || without_python
printf '%s' "$input" | "$python" "$here/lock.py" "$state" || without_python
