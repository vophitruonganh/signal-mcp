"""Safety gate for signal-cli commands run through the plugin. Unknown commands are locked."""
import os
import re
import unicodedata

# Read only.
READ = {"listGroups", "listContacts", "listIdentities", "listStickerPacks", "listDevices", "listCalls",
        "listAccounts", "getUserStatus", "getAttachment", "getAvatar", "getSticker"}
# Act on a chat: the target must be one the user selected.
CHAT = {"send", "sendReaction", "sendTyping", "sendReceipt", "sendPollCreate", "sendPollVote",
        "sendPollTerminate", "sendPinMessage", "sendUnpinMessage", "sendAdminDelete", "remoteDelete",
        "sendMessageRequestResponse", "quitGroup", "updateGroup", "startCall"}
# Only sync with the user's own devices.
OPEN = {"sendContacts", "sendSyncRequest"}
# Everything else (devices, registration, PIN, data deletion, blocking, profile, creating, joining or
# terminating groups, answering calls, sticker packs, stories) needs the user to unlock it.

# Text the plugin may send without asking, when it goes back to the chat it is about.
SPEAK = {"send", "sendPollCreate"}
SMALL = {"sendReaction": {"groupId", "recipient", "emoji", "targetAuthor", "targetTimestamp"},
         "sendTyping": {"groupId", "recipient", "stop"},
         "sendReceipt": {"recipient", "targetTimestamp", "type"}}
OWN_DELETE = {"groupId", "recipient", "targetTimestamp"}
PLAIN = {"message", "groupId", "recipient", "noteToSelf", "mention", "textStyle", "sticker", "editTimestamp",
         "quoteTimestamp", "quoteAuthor", "quoteMessage", "quoteMention", "quoteTextStyle",
         "question", "option", "noMulti"}

FILE_KEYS = ("attachment", "avatar", "previewimage", "path")
NOT_FILES = ("attachmentDimensions", "attachmentBlurhash")


class PolicyError(Exception):
    pass


def _values(value):
    return value if isinstance(value, list) else [value]


def _is_emoji(text):
    """One emoji, including flags, skin tones and joined ones. Never words: a reaction must not carry text."""
    return (isinstance(text, str) and 0 < len(text) <= 14 and not any(c.isalpha() or c.isspace() for c in text)
            and sum(c.isdigit() for c in text) <= 1
            and any(unicodedata.category(c) in ("So", "Sm", "Me", "Po") for c in text))


def _check_files(params, allowed_dir):
    for key, value in params.items():
        lower = key.lower()
        # quoteAttachment packs a file path into "type:name:path", so it is never accepted.
        if lower.startswith("quoteattachment"):
            raise PolicyError(f"{key} is not supported.")
        if key in NOT_FILES or not lower.startswith(FILE_KEYS):
            continue
        for item in _values(value):
            if not isinstance(item, str) or item.startswith("data:"):
                continue
            if not os.path.isabs(item):
                raise PolicyError(f"{key}: only absolute paths or data: URIs are accepted.")
            real = os.path.realpath(item)
            hidden = any(part.startswith(".") for part in real.split(os.sep))
            if hidden and not real.startswith(os.path.realpath(allowed_dir) + os.sep):
                raise PolicyError(f"Hidden files and files in hidden folders cannot be attached: {item}")


def check(method, params, selected, admin_unlocked, attachment_dir, unlock_path):
    """Raise PolicyError when the command is not allowed."""
    # signal-cli may also accept group-id or plural names; only the forms checked below are let through.
    bad = [k for k in params
           if not re.fullmatch("[A-Za-z]+", k) or k in ("account", "groupIds", "recipients", "usernames")]
    if bad:
        raise PolicyError(f"Use camelCase, singular parameter names; not accepted: {bad}")
    if "message" in params and not isinstance(params["message"], str):
        raise PolicyError("message must be a string.")
    if method == "sendReaction" and not _is_emoji(params.get("emoji")):
        raise PolicyError("A reaction is one emoji.")
    _check_files(params, attachment_dir)
    creating_group = method == "updateGroup" and not params.get("groupId")
    if creating_group or method not in READ | CHAT | OPEN:
        if not admin_unlocked:
            what = "Creating a group" if creating_group else method
            raise PolicyError(
                f"{what} is locked because it can expose or destroy the account or its data. "
                f"To unlock, the user (not the agent) runs: touch {unlock_path} "
                "(delete the allow-admin file to lock again)."
            )
        return
    if method in READ:
        return
    chats = targets(params)
    if method in CHAT and not chats and not params.get("noteToSelf"):
        raise PolicyError(f"{method} needs groupId or recipient.")
    outside = [t for t in chats if not isinstance(t, str) or t not in selected]
    if outside:
        raise PolicyError(f"Not selected by the user: {outside}")


def targets(params):
    return [t for key in ("groupId", "recipient", "username") if key in params for t in _values(params[key])]


def needs_approval(method, params, elsewhere, own_message, answering=False, addressed=True):
    """Why the user must confirm this command first, or None.

    elsewhere: messages of other chats were read, so this one could carry their content or requests.
    own_message: the message being edited or deleted was sent by the plugin.
    addressed: the message being reacted to was meant for the user.
    """
    if method in READ:
        return None
    if method in SMALL and set(params) <= SMALL[method] and len(targets(params)) == 1:
        return None if addressed else "it reacts in the user's name to a message that was not for them"
    if method == "remoteDelete" and own_message and set(params) <= OWN_DELETE:
        return None
    if method not in SPEAK:
        return "it changes something or acts in the user's name"
    if any(k.lower().startswith(FILE_KEYS) and k not in NOT_FILES for k in params):
        return "it sends a file"
    if not set(params) <= PLAIN:
        return "it uses options that need a look"
    if len(targets(params)) > 1:
        return "it goes to several chats"
    if "editTimestamp" in params and not own_message:
        return "it edits a message the user wrote"
    if elsewhere and not answering and targets(params):
        return "messages of other chats were read, and this one goes to a different place"
    return None
