"""Which actions need the user's yes after Signal messages were read: deleting, making public, sending data out, running as
administrator, and touching keys or startup files. Everyday coding, git push and pull requests are not on the list.

This is a safety net for the usual ways of writing a command, not a sandbox: a disguised command can pass it.
"""
import re

SHELL_TOOLS = {"Bash", "PowerShell", "Monitor"}
DELETES, PUBLISHES, SENDS, ADMIN, SECRET, STARTUP = (
    "deletes or discards something", "publishes something", "can send data out of this computer", "changes the system",
    "reads keys or passwords", "changes what runs on its own later")

# Words that only introduce the real command: sudo-like wrappers are listed under ADMIN instead.
WRAPPER = r"(?:(?:rtk(?: bypass)?|command|builtin|exec|nohup|time|then|do|else|if|while|until|!|\{|env|nice|xargs(?: -\S+)*|timeout \S+)\s+|\w+=\S*\s+)*"
START = r"(?:^|[;&|(\n`]|\$\()\s*" + WRAPPER + r"\\?(?:[\w./~-]*/)?"
GIT = r"git(?:\s+-[cC]\s+\S+|\s+--?[\w-]+(?:=\S+)?)*\s+"
COMMANDS = [(why, re.compile(START + r"(?:" + words + r")", re.I)) for why, words in (
    (DELETES, r"(?:rm|rmdir|unlink|shred|srm|trash|truncate|dd|mkfs\S*|diskutil|Remove-Item|del)(?=\s|$)"),
    (DELETES, r"find\s[^;|&\n]*(?:-delete|-exec(?:dir)?\s+\S*(?:rm|unlink|shred))\b"),
    (DELETES, GIT + r"(?:clean|restore|reset\s[^;|&\n]*--hard|branch\s[^;|&\n]*(?:-D|--delete|-d)\b|stash\s+(?:drop|clear)|"
                    r"checkout\s(?:[^;|&\n]*\s)?(?:--|\.)(?=\s|$)|filter-branch|worktree\s+remove)"),
    # Pushing and pull requests are everyday work with an account the user connected. What asks: rewriting or deleting what is
    # on the server, a new destination, and making something public.
    (DELETES, GIT + r"push\b[^;|&\n]*\s(?:--force(?=\s|$)|-[a-z]*[fd][a-z]*(?=\s|$)|--delete\b|--mirror\b|--prune\b|[+:]\S)"),
    (SENDS, GIT + r"remote\s+(?:add|set-url)\b"),
    (PUBLISHES, r"gh\s+(?:repo|gist|release|secret|variable)\s+(?:create|delete|edit|upload|set|rename|archive)\b"),
    (DELETES, r"gh\s+\w+\s+delete\b"),
    (PUBLISHES, r"gh\s+api\s[^;|&\n]*(?:-X|--method)[\s=]*(?:DELETE|PUT|PATCH)\b"),
    (PUBLISHES, r"(?:npm|pnpm|yarn|cargo|poetry|uv|gem|twine|docker|podman)\s+(?:publish|push|upload)\b"),
    (PUBLISHES, r"(?:kubectl|helm|terraform|tofu|pulumi)\s[^;|&\n]*\b(?:apply|delete|destroy|install|upgrade|up|scale|exec)\b"),
    (PUBLISHES, r"(?:vercel|netlify|fly|flyctl|heroku|wrangler|firebase|eas|serverless)\b"),
    (SENDS, r"(?:wget|scp|sftp|ftp|ssh|nc|ncat|netcat|socat|telnet|mail|mailx|sendmail|aws|gcloud|gsutil|az|rclone|"
            r"Invoke-WebRequest|iwr)(?=\s|$)"),
    (SENDS, r"rsync\s[^;|&\n]*\S:"),
    (ADMIN, r"(?:sudo|doas|su|launchctl|crontab|at|osascript|defaults|systemsetup|csrutil|spctl|dscl|killall|shutdown|reboot)(?=\s|$)"),
)]
PUSH = re.compile(START + GIT + r"push\b", re.I)
PUSH_TO_ADDRESS = re.compile(r"\bpush\b[^;|&\n]*(?:://|\S@\S+:)")
CURL = re.compile(START + r"curl\b([^;|&\n]*)", re.I)
LOCAL = re.compile(r"https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?(?=[/?\s'\"]|$)\S*", re.I)
FED_TO_SHELL = re.compile(r"\|\s*(?:\S*/)?(?:ba|z|da)?sh\b|(?:^|[\s;&|/])(?:ba|z|da)?sh\s+(?:-s\b|<)", re.I)
NESTED = re.compile(r"(?:^|[\s;&|/(])(?:(?:ba|z|da)?sh\s+(?:-\w+\s+)*-\w*c\b|eval\b)", re.I)
IN_CODE = re.compile(r"\brmtree\b|\bos\.(?:remove|unlink|rmdir)\b|\brm(?:dir)?Sync\b|\bunlink(?:Sync)?\(|\.unlink\(|\bfs\.rm\b|"
                     r"\b(?:drop|truncate)\s+(?:table|database|schema)\b|\bdelete\s+from\b", re.I)
RUNS_CODE = re.compile(r"(?:^|[\s;&|/(])(?:python[\d.]*|node|deno|bun|ruby|perl|php|psql|mysql|sqlite3)\b", re.I)
SECRETS = re.compile(r"(?:^|[\s/'\"=<@])(?:\.env(?:\.(?:local|prod\w*|dev\w*|staging|test))?(?=$|[\s'\";|&)<>])|\.ssh(?:/|$)|\.aws/|\.gnupg|"
                     r"\.netrc|\.npmrc|\.pypirc|id_(?:rsa|ed25519|ecdsa)\b)|\.(?:pem|p12|keychain(?:-db)?)(?=$|[\s'\"])")
STARTS_ITSELF = re.compile(r"(?:^|[\s/'\"~>])\.(?:zshrc|zshenv|zprofile|bashrc|bash_profile|profile|gitconfig)\b|LaunchAgents|LaunchDaemons|"
                           r"\.git/hooks/|\.claude/settings[\w.]*\.json|\.husky/")
WRITES = re.compile(r">|\btee\b|\b(?:cp|mv|ln|install|sed)\b")
VERB = re.compile(r"(?:^|_)(?:delete|remove|send|post|publish|deploy|share|upload|submit|pay|transfer|purchase|trash|reply|forward)(?:_|$)")


def plain(command):
    """The command without text that is only data: quoted strings and the body of a here-document written to a file."""
    if not RUNS_CODE.search(command) and not FED_TO_SHELL.search(command):
        command = re.sub(r"(<<-?\s*(['\"]?)(\w+)\2[^\n]*)\n.*?^\s*\3\s*$", r"\1", command, flags=re.S | re.M)
    command = re.sub(r"(['\"])([\w./-]+)\1", r"\2", command)
    if NESTED.search(command):
        return re.sub(r"['\"]", "\n", command)
    command = re.sub(r"'[^']*'", "''", command)
    return re.sub(r'"((?:[^"\\]|\\.)*)"', lambda m: m.group(0) if re.search(r"\$\(|`", m.group(1)) else '""', command, flags=re.S)


def in_command(command):
    text = plain(command)
    for why, pattern in COMMANDS:
        if pattern.search(text):
            return why
    if PUSH.search(text) and PUSH_TO_ADDRESS.search(command):
        return SENDS
    if CURL.search(text) and (not LOCAL.search(command) or re.search(r"https?://", LOCAL.sub("", command))):
        return SENDS
    if FED_TO_SHELL.search(text):
        return "runs a script this check cannot read"
    if RUNS_CODE.search(text) and IN_CODE.search(command):
        return DELETES
    if SECRETS.search(text):
        return SECRET
    if STARTS_ITSELF.search(text) and WRITES.search(text):
        return STARTUP
    return None


def reason(tool, args):
    """Why this action needs a yes, or None when it does not."""
    if tool in SHELL_TOOLS:
        return in_command(str(args.get("command") or ""))
    if tool in ("Read", "Edit", "Write", "NotebookEdit"):
        path = str(args.get("file_path") or args.get("notebook_path") or "")
        if SECRETS.search(path):
            return SECRET
        return STARTUP if tool != "Read" and STARTS_ITSELF.search(path) else None
    if tool == "WebFetch":
        url = str(args.get("url") or "")
        return SENDS if "?" in url or len(url) > 200 else None
    if tool in ("CronCreate", "RemoteTrigger"):
        return STARTUP
    if tool.startswith("mcp__") and not tool.startswith("mcp__ccd_"):
        for key in ("command", "code", "script"):
            why = isinstance(args.get(key), str) and in_command(args[key])
            if why:
                return why
        name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", tool.split("__")[-1]).replace("-", "_").lower()
        if VERB.search(name):
            return "deletes, publishes or sends something"
    return None
