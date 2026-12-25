"""Checks on text before it leaves for a chat: secrets, the user's blocked words, links that carry data."""
import re
import unicodedata

SECRETS = [re.compile(p) for p in (
    r"-----BEGIN [A-Z ]*PRIVATE KEY",
    r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b",
    r"\bgh[pousr]_[A-Za-z0-9]{30,}",
    r"\bgithub_pat_[A-Za-z0-9_]{30,}",
    r"\bglpat-[A-Za-z0-9_-]{20,}",
    r"\bsk-[A-Za-z0-9_-]{20,}",
    r"\b[sr]k_live_[A-Za-z0-9]{16,}",
    r"\bxox[abeoprs]-[A-Za-z0-9-]{10,}",
    r"\bAIza[0-9A-Za-z_-]{35}",
    r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
    r"\bsgnl://linkdevice",
)]
LINK = re.compile(r"https?://[^\s<>()\"']+", re.I)
PACKED = re.compile(r"[A-Za-z0-9+=%]{48,}")  # readable addresses have separators; packed data does not
CJK = re.compile("[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\u0e00-\u0e7f]")  # written without spaces


def fold(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    return "".join(c for c in text if unicodedata.category(c) != "Cf")  # zero-width characters


def strings(value):
    """Every piece of text in command parameters, however deep."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        value = list(value.values())
    return [s for item in value for s in strings(item)] if isinstance(value, (list, tuple)) else []


def forbidden(text, blocked=()):
    """Why this text must not be sent, or None."""
    joined = "".join(c for c in text if unicodedata.category(c) != "Cf")
    if any(p.search(joined) for p in SECRETS):
        return "it looks like it contains a password, key or token"
    folded = fold(text)
    for word in blocked:
        wanted = fold(word).strip()
        pattern = re.escape(wanted) if CJK.search(wanted) else rf"(?<!\w){re.escape(wanted)}(?!\w)"
        if wanted and re.search(pattern, folded):
            return "it contains a word the user blocked"
    return None


def carries_data(text, known=""):
    """A link with a long opaque part or a long query that was not already in the chat."""
    for link in LINK.findall(text):
        if link in known:
            continue
        query = link.partition("?")[2]
        if len(query) > 100 or PACKED.search(link):
            return link
    return None
