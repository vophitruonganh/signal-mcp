"""Turn light Markdown into plain text plus Signal text styles.

Signal does not read Markdown: styles are sent as "start:length:STYLE", counted in UTF-16 code units.
"""
import re

PATTERN = re.compile(
    r"\\(?P<escaped>[\\*~`|])"
    r"|(?s:```(?:[\w+-]*\n)?(?P<fence>.*?)\n?```)"
    r"|`(?P<code>[^`\n]+)`"
    r"|\*\*(?=[^\s*])(?P<bold>.+?(?<=[^\s])(?<!\*\*))\*\*"
    r"|~~(?=\S)(?P<strike>.+?)(?<=\S)~~"
    r"|\|\|(?=\S)(?P<spoiler>.+?)(?<=\S)\|\|"
    r"|(?<![\w*])\*(?=[^\s*])(?P<italic>.+?)(?<=[^\s*])\*(?![\w*])"
)
STYLES = {"fence": "MONOSPACE", "code": "MONOSPACE", "bold": "BOLD", "strike": "STRIKETHROUGH",
          "spoiler": "SPOILER", "italic": "ITALIC"}
LITERAL = ("escaped", "fence", "code")  # nothing inside is parsed


def units(text):
    """Length in UTF-16 code units."""
    return len(text.encode("utf-16-le")) // 2


def index_of(text, offset):
    """Python index of a UTF-16 offset."""
    return len(text.encode("utf-16-le")[: offset * 2].decode("utf-16-le", "ignore"))


def convert(source):
    """Return (plain text, [(start, end, style)], where[i] = plain index of source index i)."""
    out, styles, where = [], [], [0] * (len(source) + 1)

    def copy(start, end):
        for i in range(start, end):
            where[i] = len(out)
            out.append(source[i])

    def drop(start, end):
        for i in range(start, end):
            where[i] = len(out)

    def walk(start, end):
        position = start
        while True:
            match = PATTERN.search(source, position, end)
            if not match:
                break
            kind = match.lastgroup
            inner_start, inner_end = match.span(kind)
            # "***x***": the outer bold ends at the last pair of stars.
            stop = match.end()
            if kind == "bold":
                while stop < end and source[stop] == "*":
                    stop += 1
                    inner_end += 1
            copy(position, match.start())
            drop(match.start(), inner_start)
            begin = len(out)
            if kind in LITERAL:
                copy(inner_start, inner_end)
            else:
                walk(inner_start, inner_end)
            if kind in STYLES and len(out) > begin:
                styles.append((begin, len(out), STYLES[kind]))
            drop(inner_end, stop)
            position = stop
        copy(position, end)

    walk(0, len(source))
    where[len(source)] = len(out)
    return "".join(out), styles, where


def style_string(plain, start, end, style):
    return f"{units(plain[:start])}:{units(plain[start:end])}:{style}"
