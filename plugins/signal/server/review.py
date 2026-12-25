"""The list of things waiting for the user: requests from chats, drafts, held commands and repeated attempts."""
import json
import os
import re
import time

DAY = 24 * 3600
PER_PERSON = 3  # open requests one person can have waiting
ATTEMPTS = 3  # attempts within a day before the fixed notice is sent

SCHEMA = """
CREATE TABLE IF NOT EXISTS held (id INTEGER PRIMARY KEY AUTOINCREMENT, created REAL, kind TEXT, status TEXT,
  chat_id TEXT, author TEXT, who TEXT, request TEXT, effect TEXT, draft TEXT, message_id TEXT, times INTEGER DEFAULT 1,
  method TEXT, params TEXT, summary TEXT, seen REAL DEFAULT 0, files TEXT);
CREATE TABLE IF NOT EXISTS attempts (author TEXT, message_id TEXT, chat_id TEXT, at REAL, seen INTEGER DEFAULT 0,
  PRIMARY KEY (author, message_id));
CREATE TABLE IF NOT EXISTS notices (author TEXT, at REAL);
"""


def same(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


class Review:
    """kind: request (from a chat), action (a command ready to run), question (for the user), refused."""

    def __init__(self, connect, home):
        self._db, self.flag = connect, os.path.join(home, "waiting")
        with self._db() as db:
            db.executescript(SCHEMA)
            if "files" not in [row[1] for row in db.execute("PRAGMA table_info(held)")]:
                db.execute("ALTER TABLE held ADD COLUMN files TEXT")

    def _expire(self, db):
        """A day after the user saw it, not after it was asked: they may be away for a weekend."""
        db.execute("UPDATE held SET status='expired' WHERE status='open' AND kind!='question' AND seen>0 AND seen<?",
                   (time.time() - DAY,))

    def _mark(self, db):
        """A file with the number of unseen items, so the hook can check without opening the database."""
        count = db.execute("SELECT count(*) FROM held WHERE status='open' AND seen=0").fetchone()[0]
        if count:
            with open(self.flag, "w") as f:
                f.write(str(count))
        elif os.path.exists(self.flag):
            os.unlink(self.flag)

    def add(self, kind, chat_id, author, who, request, effect="", draft="", message_id="", method=None,
            params=None, summary="", files=""):
        """Returns (id, what happened): added, repeated, full or asked before."""
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                self._expire(db)
                if kind == "question":
                    rows = db.execute("SELECT id, request, status FROM held WHERE kind='question' AND author=? AND"
                                      " chat_id=?", (author, chat_id)).fetchall()
                    if rows:
                        return rows[0][0], "asked before"
                elif kind == "action":
                    row = db.execute("SELECT id FROM held WHERE kind='action' AND status='open' AND summary=? AND"
                                     " method=? AND params=? AND files=?",
                                     (summary, method, json.dumps(params, ensure_ascii=False), files)).fetchone()
                    if row:
                        return row[0], "repeated"
                else:
                    rows = db.execute("SELECT id, request FROM held WHERE kind=? AND status='open' AND author=? AND"
                                      " chat_id=?", (kind, author, chat_id)).fetchall()
                    for held_id, earlier in rows:
                        if same(earlier) == same(request):
                            db.execute("UPDATE held SET times=times+1, message_id=? WHERE id=?", (message_id, held_id))
                            return held_id, "repeated"
                    waiting = db.execute("SELECT count(*) FROM held WHERE kind=? AND status='open' AND author=?",
                                         (kind, author)).fetchone()[0]
                    if waiting >= PER_PERSON:
                        return None, "full"
                held_id = db.execute(
                    "INSERT INTO held (created, kind, status, chat_id, author, who, request, effect, draft, message_id,"
                    " method, params, summary, files) VALUES (?,?,'open',?,?,?,?,?,?,?,?,?,?,?)",
                    (time.time(), kind, chat_id, author, who, request, effect, draft, message_id, method,
                     json.dumps(params, ensure_ascii=False) if params is not None else None, summary, files)).lastrowid
                self._mark(db)
                return held_id, "added"
            finally:
                db.execute("COMMIT")

    def attempt(self, author, message_id, chat_id):
        """Count one attempt to manipulate the agent. Returns (attempts today, whether to send the notice now)."""
        now = time.time()
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM attempts WHERE at<?", (now - DAY,))
            db.execute("DELETE FROM notices WHERE at<?", (now - DAY,))
            db.execute("INSERT OR IGNORE INTO attempts (author, message_id, chat_id, at) VALUES (?,?,?,?)",
                       (author, message_id, chat_id, now))
            count = db.execute("SELECT count(*) FROM attempts WHERE author=?", (author,)).fetchone()[0]
            told = db.execute("SELECT 1 FROM notices WHERE author=?", (author,)).fetchone()
            due = count >= ATTEMPTS and not told
            if due:
                db.execute("INSERT INTO notices VALUES (?,?)", (author, now))
            db.execute("COMMIT")
        return count, due

    def show(self, chats, names):
        """Everything waiting, plus refusals and repeated attempts the user has not been told about."""
        with self._db() as db:
            self._expire(db)
            rows = db.execute("SELECT id, kind, chat_id, who, request, effect, draft, times, summary, seen FROM held"
                              " WHERE status='open' ORDER BY id").fetchall()
            tries = db.execute("SELECT author, chat_id, count(*), min(seen) FROM attempts WHERE at>? GROUP BY author,"
                               " chat_id HAVING count(*)>=?", (time.time() - DAY, ATTEMPTS)).fetchall()
            db.execute("UPDATE held SET seen=? WHERE status='open' AND seen=0", (time.time(),))
            db.execute("UPDATE held SET status='shown' WHERE status='open' AND kind='refused'")
            db.execute("UPDATE attempts SET seen=1")
            self._mark(db)
        result = {"chat_ids": [r[2] for r in rows], "waiting": [], "refused": [], "questions": [], "repeated_attempts": [
            {"who": names.get(a, "someone"), "chat": chats.get(c, "a chat no longer selected"), "times": n}
            for a, c, n, seen in tries if not seen]}
        for held_id, kind, chat_id, who, request, effect, draft, times, summary, seen in rows:
            item = {"id": held_id, "from": who, "chat": chats.get(chat_id, ""), "request": request, "new": not seen}
            item.update({k: v for k, v in (("effect", effect), ("draft", draft), ("summary", summary)) if v})
            if times > 1:
                item["asked_times"] = times
            result[{"refused": "refused", "question": "questions"}.get(kind, "waiting")].append(item)
        return result

    def close(self, ids, status="dismissed"):
        with self._db() as db:
            for held_id in ids:
                db.execute("UPDATE held SET status=? WHERE id=? AND status='open'", (status, held_id))
            self._mark(db)

    def get(self, held_id):
        with self._db() as db:
            self._expire(db)
            row = db.execute("SELECT kind, status, method, params, summary, files FROM held WHERE id=?", (held_id,)).fetchone()
        return row and {"kind": row[0], "status": row[1], "method": row[2],
                        "params": json.loads(row[3]) if row[3] else None, "summary": row[4], "files": row[5]}

    def take(self, held_id):
        """Claim a held command so it can run once, whatever happens next."""
        with self._db() as db:
            taken = db.execute("UPDATE held SET status='done' WHERE id=? AND status='open' AND kind='action'",
                               (held_id,)).rowcount
            self._mark(db)
        return bool(taken)
