"""Single home for path checks that keep tool input inside a directory we own (CWE-22).

Config names, source names, workflow names and skill names all end up as one
component of a filesystem path. ``fetch_config`` destinations are a whole
relative path under the configs directory. Every boundary that turns user or
tool input into such a path validates it here, so the next traversal fix is
applied once, not in four copies.
"""

from __future__ import annotations

import re
from tempfile import TemporaryDirectory
from pathlib import Path

# Allowlist, not a denylist: a leading letter or digit rules out ``.``, ``..``,
# ``.git`` and other dot-files; the character class rules out separators on
# both platforms, drive prefixes, NUL bytes and whitespace.
SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def validate_path_segment(name: object, *, label: str = "name") -> str:
    """Return ``name`` if it is safe to use as a single path segment.

    Raises:
        ValueError: for anything that is not a non-empty ASCII slug made of
            letters, digits, ``.``, ``_`` and ``-`` starting with a letter or
            digit, or that contains ``..``.
    """
    if not isinstance(name, str) or not SAFE_SEGMENT_RE.match(name) or ".." in name:
        raise ValueError(
            f"Invalid {label} {name!r}: must be a single path segment that starts with a "
            "letter or digit and uses only letters, digits, '.', '_' or '-'."
        )
    return name


def resolve_within(base: Path | str, destination: Path | str, *, label: str = "path") -> Path:
    """Resolve ``destination`` and require the result to stay inside ``base``.

    Symlinks and ``..`` are resolved before the check. An absolute destination
    is accepted only when it resolves inside ``base``. ``base`` itself is inside.

    Raises:
        ValueError: when ``destination`` is not a filesystem path or escapes
            ``base``.
    """
    try:
        base_path = Path(base).expanduser().resolve()
        resolved = Path(destination).expanduser().resolve()
    except (TypeError, ValueError, OSError, RuntimeError) as exc:
        raise ValueError(f"Invalid {label} {destination!r}: must stay inside {base}.") from exc
    if not resolved.is_relative_to(base_path):
        raise ValueError(f"Invalid {label} {destination!r}: must stay inside {base_path}.")
    return resolved


def configs_directory() -> Path:
    """The configs directory ``fetch_config`` may write into, relative to the cwd."""
    return Path("configs").resolve()


def resolve_config_output(destination: str | Path, config_name: str) -> Path:
    """Return ``<destination>/<config_name>.json`` when it stays inside configs/.

    The destination directory and the written filename are resolved separately.
    A symlink at either one cannot point the write outside the configs directory,
    and the filename is still required to be one safe path segment.

    Raises:
        ValueError: when the config name is not one safe segment, or when the
            destination or the output file resolves outside the configs directory.
    """
    safe_name = validate_path_segment(config_name, label="config name")
    base = configs_directory()
    dest_dir = resolve_within(base, destination, label="destination")
    return resolve_within(base, dest_dir / f"{safe_name}.json", label="config file")


def new_install_config_dir(config_name: str) -> TemporaryDirectory:
    """Isolate an automatic download from project presets and concurrent installs."""
    validate_path_segment(config_name, label="config name")
    folder = configs_directory()
    folder.mkdir(parents=True, exist_ok=True)
    return TemporaryDirectory(dir=folder, prefix=".install-")
