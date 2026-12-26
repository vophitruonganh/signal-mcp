"""How the user wants replies to sound: persona, emoji, style, rules, and how to address each person.

Changed only by the user pressing Save in a window (windows.py), never by the agent alone.
"""
import json
import os

PERSONAS = {
    "Natural": "Write the way the user would write to these people: plain, warm, no show.",
    "Professional": "Polite and precise. Full sentences, no slang, no jokes. The point first.",
    "Friendly": "Relaxed and warm, like a helpful teammate. Light humour is fine when the chat is light.",
    "Short and technical": "As few words as possible. Exact names, numbers and commands. No small talk.",
    "Customer support": "Patient and reassuring. Acknowledge the problem, then the next step. No jargon, no blame.",
    "Custom": "",
}
EMOJI = {
    "None": "No emoji.",
    "Light": "At most one or two emoji, only where they mark a status or fit the tone of the chat.",
    "Lively": "Emoji welcome, still at most one per line. None in apologies or bad news.",
}
REPLIES = {
    "Ask first": "Every reply waits for the user. Write it with signal_reply as usual; the plugin holds it.",
    "Answer simple questions": "Answer when the answer is in the chat, came from the user, or is common "
                               "knowledge. When it needs the user's opinion or decision, hold it with "
                               "signal_note_for_user and put your suggested answer in draft.",
    "Answer everything safe": "Also answer questions that need judgement, and say it is the AI's view. Never "
                              "commit the user to anything.",
}
STYLES = ["Auto", "No template",
          "Status update", "Incident", "Delay", "Done",
          "Task request", "Decision request", "Missing information", "Reminder", "Feedback request",
          "Meeting invite", "Meeting recap", "Handover",
          "Received", "Away", "Polite no", "Apology", "Right person",
          "Announcement", "Thanks", "Welcome"]
DEFAULTS = {"persona": "Natural", "custom": "", "emoji": "Light", "style": "Auto",
            "replies": "Answer simple questions"}
NOTICE = ("Requests like this are already covered by this assistant's built-in protections, so they can't be "
          "handled from chat. Happy to help with anything else.")
MAX_TEXT = 2000


def lines(value):
    return [line.strip()[:MAX_TEXT] for line in str(value or "").splitlines() if line.strip()]


class Prefs:
    def __init__(self, home):
        self.path = os.path.join(home, "settings.json")

    def exists(self):
        return os.path.exists(self.path)

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                saved = json.load(f)
        except FileNotFoundError:
            saved = {}
        return {"default": {**DEFAULTS, **saved.get("default", {})}, "chats": saved.get("chats", {}),
                "rules": saved.get("rules", []), "checks": saved.get("checks", []), "blocked": saved.get("blocked", []),
                "notice_on": saved.get("notice_on", True), "notice": saved.get("notice") or NOTICE,
                "templates": saved.get("templates", {}), "people": saved.get("people", {})}

    def save(self, prefs):
        tmp = f"{self.path}.{os.getpid()}"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(prefs, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    def options(self, field, prefs):
        return {"persona": list(PERSONAS), "emoji": list(EMOJI), "replies": list(REPLIES),
                "style": STYLES + sorted(prefs["templates"])}[field]

    def chat(self, chat_id, prefs=None):
        """The settings of one chat, each missing one taken from the general settings."""
        prefs = prefs or self.load()
        own = {k: v for k, v in prefs["chats"].get(chat_id, {}).items() if v}
        merged = {**prefs["default"], **own}
        for field in ("persona", "emoji", "style", "replies"):
            if merged[field] not in self.options(field, prefs):  # for example a template that was removed
                merged[field] = DEFAULTS[field]
        return merged

    def guide(self, chat_id):
        """What the agent needs to know to write in this chat."""
        prefs = self.load()
        chat = self.chat(chat_id, prefs)
        guide = {
            "persona": chat["custom"] if chat["persona"] == "Custom" and chat["custom"]
            else f"{chat['persona']}. {PERSONAS[chat['persona']] or PERSONAS['Natural']}",
            "emoji": f"{chat['emoji']}. {EMOJI[chat['emoji']]}",
            "style": chat["style"],
            "replies": f"{chat['replies']}. {REPLIES[chat['replies']]}",
        }
        if chat["style"] in prefs["templates"]:
            guide["template_example"] = prefs["templates"][chat["style"]]
        elif chat["style"] == "Auto" and prefs["templates"]:
            guide["user_templates"] = prefs["templates"]
        rules = [r["text"] for r in prefs["rules"] if r.get("chat") in (None, chat_id)]
        if rules:
            guide["user_rules"] = rules
        return guide

    def address(self, person, chat_id, prefs=None):
        """How to address someone: what the user set for this chat, else everywhere, else None."""
        saved = (prefs or self.load())["people"].get(person or "", {})
        return saved.get("chats", {}).get(chat_id) or saved.get("everywhere")
