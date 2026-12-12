"""Locate YAML frontmatter without changing its contents."""

import re

_FENCE = re.compile(r"^---(?=[ \t]*\r?$)", re.MULTILINE)


def split_frontmatter(text: str) -> tuple[str, str] | None:
    """Return the raw header and body, or None if there is no complete block.

    Only an unindented line containing three dashes ends the header. Preserve
    surrounding whitespace so callers can rewrite the header without changing
    the body or line endings.
    """
    opening = _FENCE.match(text)
    if not opening:
        return None
    closing = _FENCE.search(text, opening.end())
    if not closing:
        return None
    return text[opening.end() : closing.start()], text[closing.end() :]
