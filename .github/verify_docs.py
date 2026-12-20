"""Check the Discussions README offline from the repository root."""

import posixpath
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROUTES = {
    "conversation": "https://github.com/orgs/ohpp-org/discussions",
    "public guide": "https://itsrobbie.github.io/open-human-participation-protocol/",
    "specification": "https://github.com/itsrobbie/open-human-participation-protocol/blob/main/docs/04-specification/README.md",
    "security policy": "https://github.com/ohpp-org/.github/blob/main/SECURITY.md",
}
README = Path("README.md")


def fail(line, reason):
    raise SystemExit(f"{README}:{line}: {reason}")


def reference_key(label):
    return " ".join(label.casefold().split())


tracked = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
paths = set()
for name in tracked:
    path = Path(name)
    if name and path.is_file() and not path.is_symlink():
        paths.add(path)
        paths.update(path.parents)

if README not in paths or not README.is_file():
    fail(1, "missing or untracked README")
try:
    text = README.read_text(encoding="utf-8")
except UnicodeDecodeError as error:
    fail(error.object[:error.start].count(b"\n") + 1, "invalid UTF-8")
if not text.strip():
    fail(1, "empty README")

inline = re.compile(
    r"(!?)\[([^]]*)\]\(\s*(<[^>]*>|[^\s)]*)"
    r"""(?:\s+["'][^)]*["'])?\s*\)"""
)
references = {}
definitions = {}
for match in re.finditer(r"(?m)^ {0,3}\[([^]]+)\]:[ \t]*(?:\r?\n[ \t]*)?(<[^>]+>|\S+)", text):
    key = reference_key(match[1])
    if key in references:
        fail(text.count("\n", 0, match.start()) + 1, f"duplicate reference {key}")
    references[key] = match[2]
    definitions.setdefault(text.count("\n", 0, match.start()) + 1, []).append(("", "", match[2]))
seen = set()
for number, line in enumerate(text.splitlines(), 1):
    if re.match(r"^\s*(?:<{7}|={7}|>{7}|\|{7})", line):
        fail(number, "unresolved conflict marker")

    links = inline.findall(line) + definitions.get(number, [])
    for image, label, key in re.findall(r"(!?)\[([^]]+)\]\[([^]]*)\]", line):
        target = references.get(reference_key(key or label))
        if not target:
            fail(number, f"missing reference {key or label}")
        links.append((image, label, target))
    for image, label, target in links:
        target = target.strip("<>")
        if not image:
            for purpose, expected in ROUTES.items():
                if re.search(rf"\b{purpose}\b", label.casefold()):
                    if target != expected:
                        fail(number, f"{purpose} must point to {expected}")
                    seen.add(purpose)

        try:
            url = urlsplit(target)
        except ValueError as error:
            fail(number, f"invalid link {target}: {error}")
        if not url.scheme and not url.netloc:
            path = unquote(url.path).lstrip("/")
            if Path(posixpath.normpath(path)) not in paths:
                fail(number, f"missing or incorrectly cased local target {target}")

if seen != ROUTES.keys():
    fail(1, f"missing routes: {', '.join(sorted(ROUTES.keys() - seen))}")
