"""Shared Markdown for the entry point of a generated skill."""

import re
from pathlib import Path
from urllib.parse import quote

import yaml


def split_frontmatter(content: str) -> tuple[str | None, str]:
    """Split only a complete leading YAML block, preserving the Markdown body."""
    match = re.match(r"\A\ufeff?---[ \t]*\r?\n(.*?)^---[ \t]*(?:\r?\n|$)", content, re.S | re.M)
    if not match:
        return None, content
    return match.group(1), content[match.end() :]


def read_frontmatter(content: str) -> dict:
    """Read skill metadata, returning an empty mapping on missing or invalid YAML."""
    raw, _body = split_frontmatter(content)
    if not raw:
        return {}
    try:
        fields = yaml.safe_load(raw)
    except yaml.YAMLError:
        return {}
    return fields if isinstance(fields, dict) else {}


def skill_slug(name: str) -> str:
    """Normalize a display name for discovery and installation."""
    return re.sub(r"[\W_]+", "-", name.lower())[:64].strip("-") or "project"


def frontmatter(name: str, description: str, *, extra: dict | None = None, **versions: str) -> str:
    """Quote YAML scalars safely and omit unset version fields."""
    fields: dict = {
        "name": skill_slug(name),
        "description": description[:1024],
    }
    if extra:
        fields.update({k: v for k, v in extra.items() if k not in fields})
    metadata = {key: value for key, value in versions.items() if value}
    if metadata:
        fields["metadata"] = metadata
    data = yaml.safe_dump(fields, allow_unicode=True, sort_keys=False, width=1024)
    return f"---\n{data}---\n\n"


def reference_link(title: str, path: str) -> str:
    """Render a local Markdown link with a single-line label and a relative path."""
    label = " ".join(title.split()).replace("[", r"\[").replace("]", r"\]")
    return f"[{label}]({quote(path)})"


def reserve_reference_path(path: Path, used_paths: set[str]) -> Path:
    """Disambiguate references flattened into one folder, also on case-insensitive hosts."""
    candidate = path
    number = 1
    while candidate.as_posix().casefold() in used_paths:
        number += 1
        candidate = path.with_name(f"{path.stem}-{number}{path.suffix}")
    used_paths.add(candidate.as_posix().casefold())
    return candidate


def fenced_code(code: str, language: str = "") -> str:
    """Wrap a source example without letting an embedded fence terminate the block."""
    longest = max((len(run) for run in re.findall(r"`+", code)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}{language}\n{code}\n{fence}"
