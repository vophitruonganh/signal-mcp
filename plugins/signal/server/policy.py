"""Safety gate for signal-cli commands run through the plugin. Unknown commands are locked."""
import os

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

FILE_KEYS = ("attachment", "avatar", "previewimage", "path")
NOT_FILES = ("attachmentDimensions", "attachmentBlurhash")


class PolicyError(Exception):
    pass


def _values(value):
    return value if isinstance(value, list) else [value]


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
    bad = [k for k in params if "-" in k or "_" in k or k in ("account", "groupIds", "recipients", "usernames")]
    if bad:
        raise PolicyError(f"Use camelCase, singular parameter names; not accepted: {bad}")
    if "message" in params and not isinstance(params["message"], str):
        raise PolicyError("message must be a string.")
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
    targets = [t for key in ("groupId", "recipient", "username") if key in params for t in _values(params[key])]
    if method in CHAT and not targets and not params.get("noteToSelf"):
        raise PolicyError(f"{method} needs groupId or recipient.")
    outside = [t for t in targets if not isinstance(t, str) or t not in selected]
    if outside:
        raise PolicyError(f"Not selected by the user: {outside}")
