"""Windows (macOS) where the user, and only the user, changes settings or approves a held command.

windows.py settings [json]   how to reply; json holds changes the agent suggests, shown before Save
windows.py people [json]     how to address people
windows.py approve <id>      run one held command (used by apps that cannot ask on their own)
"""
import json
import subprocess
import sys
from pathlib import Path

import prefs as P
from signal_core import Signal, SignalError, clean, clean_text, find_member, full_name

SAME = "Same as default"
EVERYWHERE = "Everywhere"
FIELDS = (("persona", "Persona"), ("emoji", "Emoji"), ("style", "Style"), ("replies", "Replies"))


def ask(spec):
    """Show a form. Returns the values, or None when the user cancelled."""
    done = subprocess.run(["osascript", "-l", "JavaScript", str(Path(__file__).with_name("form_window.js")),
                           json.dumps(spec)], capture_output=True, text=True)
    if done.returncode:
        raise SignalError(f"The window could not open: {done.stderr.strip()}")
    return None if done.stdout.strip() == "CANCELLED" else json.loads(done.stdout)


# --- how to reply ---

def suggest(signal, change):
    """The saved settings with the agent's suggestion applied. Nothing is written here."""
    prefs, changed = signal.prefs.load(), set()
    chat_id = None
    if change.get("chat"):
        chat_id = find_chat(signal, change["chat"])
    if change.get("template_name") and change.get("template_text"):
        name = clean(change["template_name"])[:40]
        if name in P.STYLES or not name:
            raise SignalError("Choose another name for the template.")
        prefs["templates"][name] = clean_text(change["template_text"])
        changed.add(f"template:{name}")
    target = prefs["chats"].setdefault(chat_id, {}) if chat_id else prefs["default"]
    if change.get("custom_persona"):
        change = {**change, "persona": "Custom"}
        target["custom"] = clean_text(change["custom_persona"]).replace("\n", " ")
        changed.add(f"custom:{chat_id or ''}")
    for field, _ in FIELDS:
        value = change.get(field)
        if value:
            allowed = signal.prefs.options(field, prefs)
            match = next((o for o in allowed if o.casefold() == value.casefold()), None)
            if not match:
                raise SignalError(f"{field} must be one of: {', '.join(allowed)}.")
            target[field] = match
            changed.add(chat_id or "")
    if change.get("add_rule"):
        rule = {"text": clean_text(change["add_rule"]).replace("\n", " ")}
        prefs["rules"].append({**rule, "chat": chat_id} if chat_id else rule)
        changed.add("rules")
    if change.get("add_check"):
        prefs["checks"].append(clean_text(change["add_check"]).replace("\n", " "))
        changed.add("checks")
    if change.get("add_blocked_word"):
        prefs["blocked"].append(clean(change["add_blocked_word"]))
        changed.add("blocked")
    if change.get("notice"):
        prefs["notice"], prefs["notice_on"] = clean_text(change["notice"]).replace("\n", " "), True
        changed.add("notice")
    return prefs, changed


def find_chat(signal, wanted):
    chats = signal.selected()
    if wanted in chats:
        return wanted
    found = [i for i, name in chats.items() if name.casefold() == wanted.casefold()]
    if len(found) != 1:
        raise SignalError(f"No single selected chat is called {wanted!r}. Selected: {', '.join(chats.values())}.")
    return found[0]


def labels(chats):
    """A name for each chat that is unique in the window."""
    result = {}
    for chat_id, name in chats.items():
        shown, n = name, 2
        while shown in result.values():
            shown, n = f"{name} ({n})", n + 1
        result[chat_id] = shown
    return result


def settings_form(signal, prefs, changed):
    chats = labels(signal.selected())
    rows = [{"type": "columns", "labels": [title for _, title in FIELDS]}]
    for chat_id, name in {"": "All chats", **chats}.items():
        own = prefs["chats"].get(chat_id, {}) if chat_id else prefs["default"]
        rows.append({"type": "grid", "label": name, "changed": chat_id in changed, "cells": [
            {"id": f"{field}:{chat_id}", "value": own.get(field) or SAME,
             "options": ([SAME] if chat_id else []) + signal.prefs.options(field, prefs)} for field, _ in FIELDS]})
    for chat_id, name in {"": "all chats", **chats}.items():
        own = prefs["chats"].get(chat_id, {}) if chat_id else prefs["default"]
        if not chat_id or own.get("persona") == "Custom":
            rows.append({"type": "area", "id": f"custom:{chat_id}", "lines": 2, "value": own.get("custom", ""),
                         "label": f"Custom persona for {name}, in your own words. Used where Persona is set to Custom",
                         "changed": f"custom:{chat_id}" in changed})
    reverse = {chat_id: f"[{name}] " for chat_id, name in chats.items()}
    rows += [
        {"type": "area", "id": "rules", "lines": 4, "changed": "rules" in changed,
         "label": "My rules, one per line. Start with [Chat name] for one chat only",
         "value": "\n".join(reverse.get(r.get("chat"), "") + r["text"] for r in prefs["rules"]
                            if not r.get("chat") or r["chat"] in chats)},
        {"type": "area", "id": "checks", "lines": 3, "changed": "checks" in changed,
         "label": "Prompt injection rules for incoming messages, one per line. Say what to stop, or what is fine",
         "value": "\n".join(prefs["checks"])},
        {"type": "area", "id": "blocked", "lines": 2, "changed": "blocked" in changed,
         "label": "Words that must never be sent, one per line", "value": "\n".join(prefs["blocked"])},
        {"type": "check", "id": "notice_on", "value": prefs["notice_on"],
         "label": "Answer people who keep trying to misuse the assistant with this message, once:"},
        {"type": "area", "id": "notice", "lines": 2, "value": prefs["notice"], "changed": "notice" in changed},
    ]
    for name, text in prefs["templates"].items():
        rows.append({"type": "area", "id": f"template:{name}", "lines": 5, "value": text,
                     "label": f"Template: {name} (empty it to remove)", "changed": f"template:{name}" in changed})
    info = "Everything has a sensible default: press Save if you are not sure. Built-in safety rules always apply."
    if changed:
        info = "Suggested changes are marked with a dot. Nothing changes until you press Save."
    return {"title": "How should I reply?", "info": info, "rows": rows, "width": 880}


def read_settings(signal, prefs, got):
    """The window's values as settings."""
    chats = labels(signal.selected())
    new = {**prefs, "default": {}, "rules": [], "checks": P.lines(got["checks"]), "blocked": P.lines(got["blocked"]),
           "notice_on": got["notice_on"], "notice": " ".join(P.lines(got["notice"])) or P.NOTICE,
           "templates": {n: got[f"template:{n}"].strip() for n in prefs["templates"] if got[f"template:{n}"].strip()},
           "chats": {i: c for i, c in prefs["chats"].items() if i not in chats}}  # chats unticked for now
    for chat_id in ("", *chats):
        own = {field: got[f"{field}:{chat_id}"] for field, _ in FIELDS if got[f"{field}:{chat_id}"] != SAME}
        before = prefs["chats"].get(chat_id, {}) if chat_id else prefs["default"]
        custom = " ".join(P.lines(got.get(f"custom:{chat_id}", before.get("custom", ""))))
        if custom:
            own["custom"] = custom
        if not chat_id:
            new["default"] = own
        elif own:
            new["chats"][chat_id] = own
    new["rules"] = [r for r in prefs["rules"] if r.get("chat") and r["chat"] not in chats]
    for line in P.lines(got["rules"]):
        # First as the window wrote it, then as a person may type it, when only one chat can be meant.
        found = [(i, name) for i, name in chats.items() if line.startswith(f"[{name}] ")] or [
            (i, name) for i, name in chats.items() if line.casefold().startswith(f"[{name}]".casefold())]
        text = line[len(found[0][1]) + 2:].strip() if len(found) == 1 else ""
        new["rules"].append({"text": text, "chat": found[0][0]} if text else {"text": line})
    return new


def settings(signal, change=None):
    prefs, changed = suggest(signal, change or {})
    got = ask(settings_form(signal, prefs, changed))
    if got is not None:
        new = read_settings(signal, prefs, got)
        signal.prefs.save({**new, "people": signal.prefs.load()["people"]})  # saved in the other window meanwhile
    elif not signal.prefs.exists():
        signal.prefs.save(signal.prefs.load())  # seen once; do not open it again by itself
    return got is not None


# --- how to address people ---

def known_people(signal):
    """People in the selected chats: {uuid: name}. The account's owner is left out."""
    selected, found = signal.selected(), signal.call("listContacts")
    names = {c.get("uuid"): full_name(c) for c in (found if isinstance(found, list) else [])}
    people = {c["uuid"] for c in signal.contacts() if c["id"] in selected or c["uuid"] in selected}
    for group in signal.call("listGroups") or []:
        if group["id"] in selected:
            people |= {m.get("uuid") for m in group.get("members") or []}
    return {u: names[u] for u in people if u and names.get(u) and u != signal.me()}


def people(signal, suggestions=()):
    prefs, known = signal.prefs.load(), known_people(signal)
    chats = labels(signal.selected())
    scopes = [EVERYWHERE, *chats.values()]
    entries = {}  # (person, chat or None) -> [name, call, self, suggested]
    for person, saved in prefs["people"].items():
        name = known.get(person) or saved.get("name", "")
        for chat_id, how in ((None, saved.get("everywhere")), *saved.get("chats", {}).items()):
            if how and (chat_id is None or chat_id in chats):
                entries[person, chat_id] = [name, how["call"], how["self"], False]
    for s in suggestions:
        member = find_member([{"name": n, "uuid": u} for u, n in known.items()], s["name"])
        chat_id = find_chat(signal, s["chat"]) if s.get("chat") else None
        entries[member["uuid"], chat_id] = [member["name"], clean(s["call_them"]), clean(s["call_yourself"]), True]
    if not entries:
        raise SignalError("Nobody to show yet. Pass the people and how to address them.")
    keys = list(entries)
    rows = [{"type": "columns", "labels": ["Where", "Call them", "Call yourself"]}]
    for n, key in enumerate(keys):
        name, call, own, suggested = entries[key]
        rows.append({"type": "grid", "label": name, "changed": suggested, "cells": [
            {"id": f"where:{n}", "options": scopes, "value": chats.get(key[1], EVERYWHERE)},
            {"id": f"call:{n}", "value": call, "hint": "their name or title"},
            {"id": f"self:{n}", "value": own, "hint": "I, em, m\u00ecnh..."}]})
    got = ask({"title": "How do you address each other?", "rows": rows, "icon": "person.2.fill",
               "info": "Used when replying for you. Clear both boxes to forget someone. Nothing changes until you press Save."})
    if got is None:
        return False
    back = {name: chat_id for chat_id, name in chats.items()}
    new = {}
    for person, saved in prefs["people"].items():  # keep what belongs to chats that are not shown
        hidden = {i: how for i, how in saved.get("chats", {}).items() if i not in chats}
        if hidden:
            new[person] = {"name": saved.get("name", ""), "chats": hidden}
    for n, (person, _) in enumerate(keys):
        how = {"call": clean(got[f"call:{n}"]), "self": clean(got[f"self:{n}"])}
        if not (how["call"] or how["self"]):
            continue
        entry = new.setdefault(person, {"name": entries[keys[n]][0], "chats": {}})
        scope = back.get(got[f"where:{n}"])
        if scope is None:
            entry["everywhere"] = how
        else:
            entry["chats"][scope] = how
    signal.prefs.save({**signal.prefs.load(), "people": new})
    return True


# --- approving a command ---

def approve(signal, held_id):
    held = signal.review.get(held_id)
    if not held or held["kind"] != "action" or held["status"] != "open":
        raise SignalError(f"{held_id} is not waiting any more.")
    size = min(18, 3 + held["summary"].count("\n") + len(held["summary"]) // 70)
    got = ask({"title": "Allow this in Signal?", "save": "Allow once", "careful": True, "width": 560,
               "icon": "exclamationmark.shield.fill", "rows": [{"type": "note", "value": held["summary"], "lines": size}],
               "info": "Your AI assistant wants to do this. Allow it only if you asked for it."})
    if got is None:
        signal.review.close([held_id], "declined by the user")
        return False
    signal.approve(held_id, held["summary"])
    return True


def main(argv):
    signal = Signal()
    if argv[0] != "settings":
        signal.ensure_listener()  # keep storing messages that arrive while connected
    if argv[0] == "settings":
        done = settings(signal, json.loads(argv[1]) if len(argv) > 1 else None)
    elif argv[0] == "people":
        done = people(signal, json.loads(argv[1]) if len(argv) > 1 else ())
    else:
        done = approve(signal, int(argv[1]))
    print("saved" if done else "cancelled")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (SignalError, ValueError, KeyError, IndexError) as e:
        sys.exit(f"Nothing was changed: {e}")
