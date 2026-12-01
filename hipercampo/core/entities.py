"""
Entities: the rare names two memories can share.

Two short facts that share only a proper name ("team Orion" / "Team Orion takes
alerts in #orion-alerts") sit far below the similarity threshold for an
association, so the indirect path muse is for never existed: 50 short project
facts formed 2 links (measured 2026-12-01). In-corpus frequency cannot tell
"Orion" from "service" at that size (everything appears once or twice), so an
entity is recognised by its SHAPE instead:

  - capitalised in the middle of a sentence (Orion, Marta, Atlas), or
  - an identifier: letters mixed with digits or with #, _, -, . inside
    (S3, #orion-alerts, Fly.io, kestrel01)

Known blind spot, stated: a lowercase plain name ("kestrel") is not caught.
Pure numbers are not entities: a shared "3" is a coincidence, not a link.
"""

import re

_TOKEN = re.compile(r"[#@]?\w(?:[\w#\-./]*\w)?")
_IDENT = re.compile(r"(?=.*[A-Za-z])(?=.*(?:\d|[#_\-.]))")
# A sentence also starts after a list bullet or a closing bracket: real notes
# are full of "- Applied...", "· No push", "[grouped x2] - Measured..." (seen).
_SENTENCE_END = re.compile(r"(?:[.!?:;]|(?:^|\s)[-·•*–—]|\d+[.)]|[\])])\s*$")


def words(text: str) -> set[str]:
    """Every token of `text`, lowercased: what an entity is matched against."""
    return {t.lower() for t in _TOKEN.findall(text or "")}


def entities(text: str) -> set[str]:
    """Entity-shaped tokens of `text`, lowercased."""
    out: set[str] = set()
    for m in _TOKEN.finditer(text or ""):
        tok = m.group(0)
        if tok.isdigit() or len(tok) < 2:
            continue
        if _IDENT.match(tok):
            out.add(tok.lower())
            continue
        before = text[:m.start()]
        sentence_start = not before.strip() or _SENTENCE_END.search(before) is not None
        if tok[0].isupper() and not sentence_start:
            out.add(tok.lower())
    return out
