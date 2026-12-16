"""Resolve source suggestions locally, without running a scraper or contacting a URL."""

import re
from pathlib import Path
from urllib.parse import urlsplit

from skill_seekers.cli.source_detector import SourceDetector

from .registry import KNOWN_SOURCE_TYPES

_CLI_TYPES = {"web": "docs", "word": "docx", "jupyter": "notebook"}
_REMOTE_TYPES = {"docs", "github", "wiki", "video", "rss", "openapi", "confluence", "notion"}


def _name(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-").lower()


def needs_unified_config(source_type: str, value: str) -> bool:
    """Preserve a manual choice if a positional argument would change converters.

    The runner calls this in the workspace directory. For example, the CLI
    recognizes a JSON file as a config even if the user selected OpenAPI.
    """
    if source_type in {"chat", "notion", "confluence"}:
        return True
    if source_type in {"html", "config"}:
        return False
    if source_type in {"rss", "openapi"} and value.startswith(("https://", "http://")):
        return True
    try:
        detected = SourceDetector.detect(value).type
    except ValueError:
        return True
    expected = "docs" if source_type == "wiki" else source_type
    return _CLI_TYPES.get(detected, detected) != expected


def _web_service(host: str, path: str) -> tuple[str, str] | None:
    """Recognize services that the positional CLI detector treats as ordinary sites."""
    if host.endswith(".atlassian.net") and "/spaces/" in path:
        return "confluence", path.split("/spaces/")[1].split("/")[0]
    if host in {"www.notion.so", "notion.so"} or host.endswith(".notion.site"):
        return "notion", "notion"
    if path.lower().endswith(("/openapi.json", "/openapi.yaml", "/openapi.yml", "/swagger.json")):
        return "openapi", host.split(".")[0]
    return None


def detect_source(root: Path, value: str, requested: str = "auto") -> dict[str, str]:
    """Suggest a name and validate the selected type relative to the open workspace."""
    value = value.strip()
    if not value or value.startswith("-") or "\x00" in value:
        raise ValueError("Enter a URL, repository, or local path.")
    if requested != "auto" and requested not in KNOWN_SOURCE_TYPES:
        raise ValueError("Choose a supported source type.")

    remote = value.startswith(("https://", "http://"))
    if remote:
        url = urlsplit(value)
        if not url.hostname or any(ch.isspace() for ch in url.netloc):
            raise ValueError("Enter a URL with a host name.")
        service = _web_service(url.hostname, url.path)
        if service and requested in ("auto", service[0]):
            return {"type": service[0], "name": _name(service[1])}
        if requested in {"docs", "wiki", "rss", "openapi", "confluence", "notion"}:
            host = url.hostname.removeprefix("www.").removeprefix("docs.")
            return {"type": requested, "name": _name(host.split(".")[0])}
    else:
        try:
            path = root / Path(value).expanduser()
            exists = path.exists()
            if exists:
                value = str(path.resolve())
        except (OSError, RuntimeError) as exc:
            raise ValueError("Check the local path and its permissions.") from exc
        if not exists and (
            requested not in ("auto", "docs", "wiki", "github", "video")
            or value.startswith(("./", "../", "~/"))
            or Path(value).is_absolute()
        ):
            raise ValueError(f"Local path does not exist: {value}")
        if exists and requested != "auto":
            if requested == "local" and not path.is_dir():
                raise ValueError("Choose a directory for local code.")
            if requested in ("docs", "wiki", "github"):
                raise ValueError("Choose a local source type for this path.")
            return {"type": requested, "name": _name(path.name if path.is_dir() else path.stem)}

    try:
        info = SourceDetector.detect(value)
    except ValueError as exc:
        raise ValueError("Check the source or select its type manually.") from exc
    detected = _CLI_TYPES.get(info.type, info.type)
    if requested == "wiki" and detected == "docs":
        detected = "wiki"
    if requested not in ("auto", detected):
        raise ValueError("The input does not match the selected source type.")
    if remote and detected not in _REMOTE_TYPES:
        raise ValueError("Download this file and enter its local path.")
    if not remote:
        SourceDetector.validate_source(info)
    return {"type": detected, "name": _name(info.suggested_name)}
