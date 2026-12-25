"""Claude Code hook: what the agent may do on the computer while it handles Signal messages.

A turn started by a new Signal message can only reply. In a turn the user started, commands and edits need the
user's yes once Signal messages were read in it. The plugin's own files are never edited by the agent.
"""
import json
import os
import re
import sys
import time

SIGNAL_TOOL = re.compile(r"mcp__(?:plugin_signal_)?signal__(\w+)$")
USER_ONLY = {"signal_approve", "signal_settings", "signal_people", "signal_choose_chats"}
READS = {"signal_wait_for_messages", "signal_history", "signal_members", "signal_review", "signal_command"}
HARMLESS = {"ToolSearch", "TodoWrite", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet", "TaskStop"}
QUIET = HARMLESS | {"Read", "Grep", "Glob", "Skill", "AskUserQuestion", "EnterPlanMode", "ExitPlanMode"}
LOGS = re.compile(r"\.signal-mcp/(?:install|setup|daemon)\.log\b")
GLOBBED = re.compile(r"(?:^|[\s/\"'=])\.s\w*[*?\[]")  # .sig*/settings.json; other tricks still meet Claude Code's own prompt
APP = "mcp__ccd_turn__"  # the desktop app's task list
PLUGIN = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))


def answer(decision, reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision,
                                             "permissionDecisionReason": reason}}))


def inside(path, folder):
    if not path:
        return False
    path, folder = os.path.realpath(os.path.expanduser(path)), os.path.realpath(folder)
    return path == folder or path.startswith(folder + os.sep)


def is_watch(tool, args):
    """The plugin's own watcher, exactly as signal_status gives it, with nothing added."""
    word = r"('[^']+'|[\w./@+-]+)"
    words = re.fullmatch(rf"{word} -u {word}", (args.get("command") or "").strip())
    return tool == "Monitor" and bool(words) and (
        os.path.realpath(words.group(2).strip("'")) == os.path.join(PLUGIN, "server", "watch.py"))


def touches_plugin(tool, args, state):
    if tool in ("Edit", "Write", "NotebookEdit"):
        path = args.get("file_path") or args.get("notebook_path")
        return inside(path, state) or inside(path, PLUGIN)
    if tool in ("Bash", "PowerShell", "Monitor"):
        command = LOGS.sub("", args.get("command") or "")
        return ".signal-mcp" in command or "sig.sock" in command or bool(GLOBBED.search(command)) or any(
            folder in command for folder in (state, os.path.realpath(state)))
    return False


def before_tool(event, turn, state):
    tool, args = event.get("tool_name") or "", event.get("tool_input") or {}
    signal_tool = SIGNAL_TOOL.match(tool)
    if is_watch(tool, args):
        return None
    if touches_plugin(tool, args, state):
        return answer("deny", "The Signal plugin's own files are changed by the user only: use signal_settings, "
                              "signal_people or signal_choose_chats, or let the user edit them.")
    mode = ""
    if os.path.exists(turn):
        with open(turn) as f:
            mode = f.read()
    if mode != "signal":
        if signal_tool and signal_tool.group(1) in READS:
            with open(turn, "w") as f:
                f.write("read")
        elif mode and not signal_tool and tool not in QUIET and not tool.startswith(APP):
            answer("ask", "Signal messages were just read, so this needs your yes. Allow it only if you asked for it.")
        return None
    if signal_tool:
        allowed = signal_tool.group(1) not in USER_ONLY
    elif tool == "Read":
        data = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        path = args.get("file_path")
        allowed = inside(path, os.path.join(data, "signal-cli", "attachments")) or inside(path, PLUGIN)
    elif tool == "Skill":
        allowed = str(args.get("skill", "")).split(":")[0] == "signal"
    else:
        allowed = tool in HARMLESS or tool.startswith(APP)
    if not allowed:
        answer("deny", "This turn was started by a Signal message, so you can only reply. Record the request with "
                       "signal_note_for_user; the user can ask for it here.")
    return None


def on_prompt(event, turn, state):
    prompt = event.get("prompt") or ""
    if prompt.lstrip().startswith("<task-notification>"):
        if "New Signal message" in prompt:
            with open(turn, "w") as f:
                f.write("signal")
        elif os.path.exists(turn):  # another background job finished: its turn may work, but asks first
            with open(turn, "w") as f:
                f.write("read")
        return
    if os.path.exists(turn):
        os.unlink(turn)
    if os.path.exists(os.path.join(state, "waiting")):
        print("Signal: new items wait for the user. After doing what they asked, call signal_review and show them "
              "once in a short list.")


def main():
    state = sys.argv[1]
    event = json.load(sys.stdin)
    turns = os.path.join(state, "turns")
    os.makedirs(turns, exist_ok=True)
    for name in os.listdir(turns):  # sessions that were closed in the middle of a turn
        path = os.path.join(turns, name)
        if time.time() - os.path.getmtime(path) > 2 * 24 * 3600:
            os.unlink(path)
    turn = os.path.join(turns, re.sub(r"[^\w-]", "", event.get("session_id") or "none"))
    if event.get("hook_event_name") == "UserPromptSubmit":
        on_prompt(event, turn, state)
    elif event.get("hook_event_name") == "PreToolUse":
        before_tool(event, turn, state)


if __name__ == "__main__":
    main()
