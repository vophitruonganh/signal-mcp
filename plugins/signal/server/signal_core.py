"""Core of the Signal plugin: chat selection, RPC to signal-cli, filtering, inbox. Standard library only."""
import fcntl
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import unicodedata
from contextlib import closing, contextmanager

import markdown
import policy

LABEL = "┄┄┄┄┄┄┄┄┄┄\n🤖 AI content"
DEFAULT_TEMPLATE = "{message}\n\n" + LABEL + "\n"
SEEN = "👀"
TAG = re.compile(r"@\[([^\]\n]+)\]")
MAX_TEXT = 500
MAX_NAME = 100
HISTORY_PER_CHAT = 500
EXTRAS = ("reaction", "sticker", "pollCreate", "pollVote", "pollTerminate", "pinMessage",
          "unpinMessage", "contacts", "previews")
SETUP_HINT = (
    "The plugin downloads it on first launch, which takes a minute or two; progress is in "
    "~/.signal-mcp/install.log. Try again shortly."
)
LINK_HINT = "Call signal_choose_chats: it opens a window with a QR code for the user to scan with their phone."


class SignalError(Exception):
    pass


def clean(name):
    """Names are chosen by other people: no line breaks or control characters, bounded length."""
    return " ".join("".join(c if c.isprintable() else " " for c in str(name or "")).split())[:MAX_NAME]


def full_name(contact):
    """The name Signal shows: the owner's own name for the person, then their profile name."""
    profile = contact.get("profile") or {}
    for given, family in (
        (contact.get("nickGivenName"), contact.get("nickFamilyName")), (contact.get("name"), None),
        (contact.get("givenName"), contact.get("familyName")), (contact.get("profileName"), None),
        (profile.get("givenName"), profile.get("familyName")), (contact.get("username"), None),
    ):
        name = clean(" ".join(part for part in (given, family) if part))
        if name:
            return name
    return ""


def name_words(name, accents=True):
    name = unicodedata.normalize("NFC" if accents else "NFD", name.casefold())
    if not accents:
        name = "".join(c for c in name if not unicodedata.combining(c)).replace("\u0111", "d")
    return re.findall(r"\w+", name)


def find_member(members, wanted):
    """The one member called `wanted`: full name first, then some of its words, then without accents."""
    for accents in (True, False):
        words = name_words(wanted, accents)
        named = [(m, name_words(m["name"], accents)) for m in members]
        for match in (lambda have: have == words, lambda have: set(words) <= set(have)):
            found = [m for m, have in named if words and match(have)]
            if len(found) == 1:
                return found[0]
            if found:
                raise SignalError(f"Nothing sent: several members match @[{wanted}]: "
                                  + ", ".join(m["name"] for m in found) + ". Use the full name.")
    raise SignalError(f"Nothing sent: no member matches @[{wanted}]. Members: "
                      + ", ".join(m["name"] for m in members if m["name"]) + ".")


def show_mentions(data, me, number):
    """Signal puts a placeholder where someone is tagged; write the name there instead."""
    text = data.get("message") or ""
    for m in sorted(data.get("mentions") or [], key=lambda m: -(m.get("start") or 0)):
        if m.get("start") is None or not m.get("length"):
            continue
        name = clean(m.get("name"))
        if m.get("uuid") == me or (number and m.get("number") == number):
            name = "me"
        elif not name or name.startswith("+"):
            name = "someone"
        begin, end = (markdown.index_of(text, m["start"] + n) for n in (0, m["length"]))
        text = f"{text[:begin]}@{name}{text[end:]}"
    return {**data, "message": text}


def find_signal_cli(home):
    # macOS GUI apps usually do not have Homebrew on PATH.
    for path in (os.environ.get("SIGNAL_CLI"), shutil.which("signal-cli"),
                 "/opt/homebrew/bin/signal-cli", "/usr/local/bin/signal-cli",
                 os.path.join(home, "tools", "bin", "signal-cli")):
        if path and os.path.exists(path):
            return path
    return "signal-cli"


class Signal:
    def __init__(self, home=None, account=None, signal_cli=None):
        self.home = home or os.environ.get("SIGNAL_HOME") or os.path.expanduser("~/.signal-mcp")
        os.makedirs(self.home, mode=0o700, exist_ok=True)
        self.sock_path = os.path.join(self.home, "sig.sock")
        self.config_path = os.path.join(self.home, "config.json")
        self.db_path = os.path.join(self.home, "inbox.db")
        self.template_path = os.path.join(self.home, "template.txt")
        try:  # written once so the user has something to edit; never overwritten
            with open(self.template_path, "x", encoding="utf-8") as f:
                f.write(DEFAULT_TEMPLATE)
        except FileExistsError:
            pass
        self._account = account or os.environ.get("SIGNAL_ACCOUNT")
        self._fixed_cli = signal_cli
        self.signal_cli = signal_cli or find_signal_cli(self.home)
        self._me = None
        self.listening = threading.Event()
        self._listener = None
        self._listener_lock = threading.Lock()
        with self._db() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS log (id TEXT, chat_id TEXT, ts INTEGER, author TEXT, who TEXT,"
                " data TEXT, wake INTEGER, claimed INTEGER DEFAULT 0, PRIMARY KEY (chat_id, id))"
            )

    @contextmanager
    def _db(self):
        with closing(sqlite3.connect(self.db_path, timeout=10, isolation_level=None)) as db:
            yield db

    # --- daemon and RPC ---

    @staticmethod
    def _data_dir():
        return os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "signal-cli")

    def _linked(self):
        """signal-cli's account list, read from disk: its own commands block while the daemon runs."""
        try:
            with open(os.path.join(self._data_dir(), "data", "accounts.json"), encoding="utf-8") as f:
                return [a for a in json.load(f)["accounts"] if a.get("number")]
        except (OSError, ValueError, KeyError):
            return []

    def installed(self):
        if not self._fixed_cli and not shutil.which(self.signal_cli):  # it may have been downloaded since this process started
            self.signal_cli = find_signal_cli(self.home)
        return bool(shutil.which(self.signal_cli))

    def linked(self):
        return bool(self._account or self._linked())

    def account(self):
        self.installed()
        if self._account:
            return self._account
        numbers = [a["number"] for a in self._linked()]
        if len(numbers) == 1:
            self._account = numbers[0]
            return self._account
        try:
            out = subprocess.run([self.signal_cli, "-o", "json", "listAccounts"],
                                 capture_output=True, text=True, timeout=60, check=True).stdout
            numbers = [a["number"] for a in json.loads(out or "[]") if a.get("number")]
        except FileNotFoundError:
            raise SignalError(f"signal-cli was not found. {SETUP_HINT}")
        except (subprocess.SubprocessError, ValueError) as e:
            raise SignalError(f"signal-cli listAccounts failed: {getattr(e, 'stderr', None) or e}")
        if not numbers:
            raise SignalError(f"No Signal account is linked. {LINK_HINT}")
        if len(numbers) > 1:
            raise SignalError(f"Several accounts found {numbers}. Set the SIGNAL_ACCOUNT environment variable.")
        self._account = numbers[0]
        return self._account

    def _connect(self):
        s = socket.socket(socket.AF_UNIX)
        try:
            s.connect(self.sock_path)
        except OSError:
            s.close()
            raise
        return s

    def connect(self):
        """Connect to the daemon, starting it if it is not running."""
        try:
            return self._connect()
        except OSError:
            pass
        with open(os.path.join(self.home, "daemon.lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                return self._connect()  # another process just started it
            except OSError:
                pass
            account = self.account()
            if os.path.exists(self.sock_path):
                os.unlink(self.sock_path)
            log_path = os.path.join(self.home, "daemon.log")
            with open(log_path, "a") as log:
                try:
                    proc = subprocess.Popen(
                        [self.signal_cli, "-a", account, "daemon", "--socket", self.sock_path,
                         "--receive-mode", "on-connection", "--no-receive-stdout"],
                        stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True,
                    )
                except FileNotFoundError:
                    raise SignalError(f"signal-cli was not found. {SETUP_HINT}")
            deadline = time.time() + 45
            while time.time() < deadline and proc.poll() is None:
                try:
                    return self._connect()
                except OSError:
                    time.sleep(0.5)
        raise SignalError(f"The signal-cli daemon did not start. See {log_path}.")

    def call(self, method, params=None):
        with self.connect() as s:
            s.settimeout(60)
            request = {"jsonrpc": "2.0", "id": 1, "method": method}
            if params:
                request["params"] = params
            s.sendall((json.dumps(request) + "\n").encode())
            with s.makefile("r", encoding="utf-8") as f:
                for line in f:
                    msg = json.loads(line)
                    if msg.get("id") != 1:
                        continue
                    if "error" in msg:
                        raise SignalError(f"{method}: {msg['error'].get('message', msg['error'])}")
                    return msg.get("result")
        raise SignalError(f"{method}: the daemon closed the connection; it is unknown whether the command ran.")

    def me(self):
        if not self._me:
            account = self.account()
            self._me = next((a.get("uuid") for a in self._linked() if a["number"] == account), None)
        if not self._me:
            found = self.call("getUserStatus", {"recipient": [account]})
            self._me = (found[0].get("uuid") if found else None) or account
        return self._me

    # --- chat selection (made by the user through choose.py, never by the agent) ---

    def _config(self):
        try:
            with open(self.config_path, encoding="utf-8") as f:
                config = json.load(f)
        except FileNotFoundError:
            config = {}
        return {"groups": config.get("groups", []), "contacts": config.get("contacts", [])}

    def _save(self, key, entries):
        config = self._config()
        config[key] = entries
        tmp = f"{self.config_path}.{os.getpid()}"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False)
        os.replace(tmp, self.config_path)
        return [e["name"] for e in entries]

    def selected(self):
        config = self._config()
        return {e["id"]: clean(e["name"]) for e in config["groups"] + config["contacts"]}

    def _member_groups(self):
        return {g["id"]: clean(g.get("name")) for g in self.call("listGroups") or [] if g.get("isMember", True)}

    def list_groups(self):
        selected = self.selected()
        return [{"id": i, "name": n, "selected": i in selected} for i, n in self._member_groups().items()]

    def select_groups(self, group_ids):
        groups = self._member_groups()
        unknown = [i for i in group_ids if i not in groups]
        if unknown:
            raise SignalError(f"Not a group you belong to: {unknown}")
        return self._save("groups", [{"id": i, "name": groups[i]} for i in group_ids])

    def contacts(self):
        found = self.call("listContacts")
        return [
            {"id": c.get("number") or c.get("uuid"), "uuid": c.get("uuid"),
             "name": full_name(c) or clean(c.get("number") or c.get("uuid"))}
            for c in (found if isinstance(found, list) else []) if c.get("number") or c.get("uuid")
        ]

    def members(self, chat_id):
        """People in a selected group. Names only: phone numbers stay out of the conversation."""
        self._require_selected(chat_id)
        group = next((g for g in self.call("listGroups") if g["id"] == chat_id), None)
        if not group:
            raise SignalError("Only a group has members to tag.")
        found = self.call("listContacts")
        names = {c.get("uuid"): full_name(c) for c in (found if isinstance(found, list) else [])}
        return [{"name": names.get(m.get("uuid"), ""), "uuid": m.get("uuid"), "is_admin": bool(m.get("isAdmin")),
                 "is_me": m.get("uuid") == self.me()} for m in group.get("members") or []]

    def select_contacts(self, contact_ids):
        """contact_ids: phone numbers or uuids."""
        known = {key: c for c in self.contacts() for key in (c["id"], c["uuid"]) if key}
        return self._save("contacts", [
            {"id": i, "uuid": known.get(i, {}).get("uuid"), "name": known.get(i, {}).get("name", i)}
            for i in contact_ids
        ])

    def _require_selected(self, chat_id):
        if chat_id not in self.selected():
            raise SignalError("The user has not selected this chat.")

    # --- receiving ---

    def attachment_dir(self):
        return os.path.join(self._data_dir(), "attachments")

    def _content(self, data):
        content = {"untrusted_text": (data.get("message") or "")[:MAX_TEXT]}
        quote = data.get("quote")
        if quote:
            content["quote"] = {"author": quote.get("authorUuid") or quote.get("author"),
                                "untrusted_text": (quote.get("text") or "")[:MAX_TEXT]}
        if data.get("attachments"):
            content["attachments"] = [
                {"id": a.get("id"), "untrusted_filename": clean(a.get("filename")),
                 "content_type": clean(a.get("contentType")),
                 "path": os.path.join(self.attachment_dir(), os.path.basename(a.get("id") or ""))}
                for a in data["attachments"]
            ]
        extras = {k: data[k] for k in EXTRAS if data.get(k)}
        if extras:
            content["untrusted_extras"] = extras
        return content

    def _store(self, chat_id, ts, author, who, content, wake):
        with self._db() as db:
            db.execute(
                "INSERT OR IGNORE INTO log (id, chat_id, ts, author, who, data, wake) VALUES (?,?,?,?,?,?,?)",
                (f"{ts}:{author}", chat_id, ts, author, who, json.dumps(content, ensure_ascii=False), int(wake)),
            )
            db.execute(
                "DELETE FROM log WHERE chat_id=? AND rowid NOT IN"
                " (SELECT rowid FROM log WHERE chat_id=? ORDER BY ts DESC LIMIT ?)",
                (chat_id, chat_id, HISTORY_PER_CHAT),
            )

    def _chat_of(self, group_id, addresses):
        config = self._config()
        if group_id:
            return next((g["id"] for g in config["groups"] if g["id"] == group_id), None)
        addresses = {a for a in addresses if a}
        return next((c["id"] for c in config["contacts"] if addresses & {c["id"], c.get("uuid")}), None)

    def ingest(self, envelope):
        """Store messages of selected chats. Wake on a direct message, or a group tag or reply."""
        sent = (envelope.get("syncMessage") or {}).get("sentMessage")  # sent from the owner's phone
        edit = envelope.get("editMessage") or (sent or {}).get("editMessage")
        data = (edit or {}).get("dataMessage") or envelope.get("dataMessage") or sent or {}
        author = envelope.get("sourceUuid")
        if not data or not author:
            return
        group_id = (data.get("groupInfo") or {}).get("groupId")
        chat_id = self._chat_of(group_id, [sent.get("destinationUuid"), sent.get("destinationNumber")] if sent
                                else [author, envelope.get("sourceNumber")])
        if not chat_id:
            return
        deletion = data.get("remoteDelete")
        if deletion:
            target = deletion.get("targetTimestamp") or deletion.get("timestamp")
            with self._db() as db:
                db.execute("DELETE FROM log WHERE chat_id=? AND ts=? AND author=?", (chat_id, target, author))
            return
        content = self._content(show_mentions(data, self.me(), self._account))
        if not (content["untrusted_text"] or "attachments" in content or "untrusted_extras" in content):
            return
        me, number = self.me(), self._account
        own = bool(sent) or author == me or envelope.get("sourceNumber") == number
        quote = data.get("quote") or {}
        tagged = any(m.get("uuid") == me or m.get("number") == number for m in data.get("mentions") or [])
        replied = quote.get("authorUuid") == me or quote.get("authorNumber") == number
        said = content["untrusted_text"] or data.get("attachments") or data.get("sticker")
        wake = bool(said) and not own and (not group_id or tagged or replied)
        ts = int(data.get("timestamp") or envelope["timestamp"])
        who = clean(envelope.get("sourceName"))
        if edit:
            ts = int(edit["targetSentTimestamp"])
            content["edited"] = True
            with self._db() as db:
                changed = db.execute(
                    "UPDATE log SET data=?, claimed=CASE WHEN ?=1 AND wake=0 THEN 0 ELSE claimed END,"
                    " wake=max(wake, ?) WHERE chat_id=? AND ts=? AND author=?",
                    (json.dumps(content, ensure_ascii=False), int(wake), int(wake), chat_id, ts, author),
                ).rowcount
            if changed:
                return
        self._store(chat_id, ts, author, who, content, wake)

    @staticmethod
    def _message_dict(row, selected):
        message_id, chat_id, who, data = row
        return {"message_id": message_id, "chat_id": chat_id, "chat_name": selected[chat_id], "who": who,
                **json.loads(data)}

    def _unclaimed(self, db, selected, limit):
        marks = ",".join("?" * len(selected))
        return db.execute(
            f"SELECT id, chat_id, who, data FROM log WHERE wake=1 AND claimed=0 AND chat_id IN ({marks})"
            " ORDER BY ts LIMIT ?", [*selected, limit],
        ).fetchall()

    def pending(self):
        """Undelivered messages as [(message_id, chat name)], without marking them delivered."""
        selected = self.selected()
        if not selected:
            return []
        with self._db() as db:
            return [(r[0], selected[r[1]]) for r in self._unclaimed(db, selected, -1)]

    def claim(self):
        """Take undelivered messages and mark them delivered, atomically across processes."""
        selected = self.selected()
        if not selected:
            return []
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = self._unclaimed(db, selected, 20)
            db.executemany("UPDATE log SET claimed=1 WHERE id=? AND chat_id=?", [(r[0], r[1]) for r in rows])
            db.execute("COMMIT")
        return [self._message_dict(r, selected) for r in rows]

    def history(self, chat_id, limit=30):
        """Latest messages of one chat, oldest first, without marking them delivered."""
        self._require_selected(chat_id)
        with self._db() as db:
            rows = db.execute("SELECT id, chat_id, who, data FROM log WHERE chat_id=? ORDER BY ts DESC LIMIT ?",
                              (chat_id, max(1, min(limit, 100)))).fetchall()
        return [self._message_dict(r, self.selected()) for r in reversed(rows)]

    def wait(self, timeout):
        deadline = time.time() + timeout
        while True:
            messages = self.claim()
            if messages or time.time() >= deadline:
                for message in messages:
                    message["seen_reaction"] = self._mark_seen(message["message_id"])
                return messages
            time.sleep(min(1, max(0, deadline - time.time())))

    def _mark_seen(self, message_id):
        """Show the sender the message was picked up. A failure must not lose the message."""
        try:
            self.react(message_id, SEEN)
            return True
        except (SignalError, OSError):
            return False

    def _listen(self):
        with self.connect() as s, s.makefile("r", encoding="utf-8") as f:
            self.listening.set()
            for line in f:
                try:  # one bad event must not drop the connection
                    params = json.loads(line).get("params") or {}
                    envelope = params.get("envelope") or (params.get("result") or {}).get("envelope")
                    if envelope:
                        self.ingest(envelope)
                except Exception as e:
                    print(f"signal listener: skipped one event: {e}", file=sys.stderr, flush=True)

    def ensure_listener(self):
        """Start listening on first use, so sessions that never use Signal do not start the daemon."""
        with self._listener_lock:
            if not self._listener:
                self.connect().close()  # report setup errors to the caller right away
                self._start_listener()
        self.listening.wait(5)

    def _start_listener(self):
        def loop():
            while True:
                try:
                    self._listen()
                except Exception as e:  # background thread: log and reconnect
                    print(f"signal listener: {e}", file=sys.stderr, flush=True)
                self.listening.clear()
                time.sleep(3)

        self._listener = threading.Thread(target=loop, daemon=True)
        self._listener.start()

    # --- sending and commands ---

    def _template(self):
        """The user's template, read on every send so edits apply at once."""
        try:
            with open(self.template_path, encoding="utf-8") as f:
                template = f.read()
        except FileNotFoundError:
            template = DEFAULT_TEMPLATE
        if "{message}" not in template:
            raise SignalError(f"Nothing sent: {self.template_path} must contain {{message}}.")
        return template.rstrip()

    def _tag(self, params):
        """Turn @[Name] into Signal mentions."""
        message = params["message"]
        if not TAG.search(message):
            return
        if "mention" in params or "textStyle" in params:
            raise SignalError("Nothing sent: use @[Name] and Markdown, or mention and textStyle, not both.")
        members = self.members(params.get("groupId"))
        text, mentions, position = "", [], 0
        for match in TAG.finditer(message):
            text += message[position:match.start()]
            mentions.append(f"{markdown.units(text)}:1:{find_member(members, match.group(1))['uuid']}")
            text += "\ufffc"
            position = match.end()
        params["message"], params["mention"] = text + message[position:], mentions

    def _format(self, params):
        """Wrap the message in the template, turn Markdown into text styles, move offsets along."""
        template, message = self._template(), params["message"].rstrip()
        source = template.replace("{message}", message)
        plain, styles, where = markdown.convert(source)
        prefix = template.index("{message}")

        def move(entry):  # "start:length:rest", relative to the caller's message
            start, length, rest = str(entry).split(":", 2)
            first = markdown.index_of(message, int(start))
            last = markdown.index_of(message, int(start) + int(length))
            begin, end = where[prefix + first], where[prefix + last]
            return markdown.style_string(plain, begin, end, rest)

        params["message"] = plain
        for key in ("mention", "textStyle"):
            if key in params:
                values = params[key] if isinstance(params[key], list) else [params[key]]
                try:
                    params[key] = [move(v) for v in values]
                except (ValueError, IndexError):
                    raise SignalError(f"{key} entries must be start:length:value inside the message.")
        if styles:
            params["textStyle"] = params.get("textStyle", []) + [
                markdown.style_string(plain, *style) for style in styles]

    def command(self, method, params=None):
        """Run any signal-cli command through the daemon, after the safety gate."""
        params = dict(params or {})
        unlock = os.path.join(self.home, "allow-admin")
        try:
            policy.check(method, params, self.selected(), os.path.exists(unlock), self.attachment_dir(), unlock)
        except policy.PolicyError as e:
            raise SignalError(str(e))
        if method == "send" and params.get("message"):
            self._tag(params)
            self._format(params)
        return self.call(method, params)

    def _target(self, chat_id):
        self._require_selected(chat_id)
        if any(g["id"] == chat_id for g in self._config()["groups"]):
            return {"groupId": chat_id}
        return {"recipient": [chat_id]}

    def send(self, chat_id, text, quote=None, attachments=None):
        params = self._target(chat_id)
        if not text.strip() and not attachments:
            raise SignalError("The message is empty.")
        params["message"] = text if text.strip() else " "
        if attachments:
            params["attachment"] = attachments
        if quote:
            params["quoteTimestamp"], params["quoteAuthor"] = quote
        result = self.command("send", params)
        ts = (result or {}).get("timestamp")
        if ts:
            self._store(chat_id, ts, "me", "me (via plugin)", {"untrusted_text": text[:MAX_TEXT]}, False)
        return {"sent_timestamp": ts}

    def _message(self, message_id):
        selected = self.selected()
        with self._db() as db:
            rows = db.execute("SELECT ts, author, chat_id FROM log WHERE id=?", (message_id,)).fetchall()
        if not rows:
            raise SignalError(f"No message {message_id}.")
        for ts, author, chat_id in rows:
            if chat_id in selected:
                return ts, self.me() if author == "me" else author, chat_id
        raise SignalError("The user has not selected this chat.")

    def reply(self, message_id, text, attachments=None):
        ts, author, chat_id = self._message(message_id)
        return self.send(chat_id, text, quote=(ts, author), attachments=attachments)

    def react(self, message_id, emoji):
        ts, author, chat_id = self._message(message_id)
        self.command("sendReaction",
                     {**self._target(chat_id), "emoji": emoji, "targetAuthor": author, "targetTimestamp": ts})
        return "Reaction sent."

    def help(self, command=""):
        if command and not command.isalpha():
            raise SignalError("A command name contains letters only.")
        args = [command] if command else []
        try:
            return subprocess.run([self.signal_cli, *args, "--help"], capture_output=True, text=True,
                                  timeout=60).stdout
        except FileNotFoundError:
            raise SignalError(f"signal-cli was not found. {SETUP_HINT}")
