"""Tests for shared path checks (CWE-22, #462, #496)."""

from __future__ import annotations

import pytest

from skill_seekers.services.path_safety import (
    resolve_config_output,
    resolve_within,
    validate_path_segment,
)


@pytest.mark.parametrize(
    "name", ["react", "spine-unity", "my_skill_v2", "skill.v1", "temp_react", "0day", "A.b-c_d"]
)
def test_accepts_ordinary_slugs(name):
    assert validate_path_segment(name, label="config name") == name


@pytest.mark.parametrize(
    "name",
    [
        "",
        " ",
        ".",
        "..",
        ".git",
        ".hidden",
        "a..b",
        "../outside",
        "x/../y",
        "nested/source",
        "nested\\source",  # single backslash
        "/absolute",
        "C:\\cache",  # drive prefix + single backslash
        "C:",
        "a\x00b",  # embedded NUL
        "sp ace",
        "tab\tname",
        "ünïcode",
        None,
        42,
    ],
)
def test_rejects_anything_that_is_not_one_safe_segment(name):
    with pytest.raises(ValueError, match="single path segment"):
        validate_path_segment(name, label="config name")


def test_error_message_names_the_label_and_value():
    with pytest.raises(ValueError, match="Invalid workflow name '../x'"):
        validate_path_segment("../x", label="workflow name")


def test_existing_validators_delegate_to_the_shared_one():
    """One definition: workflow, config-publisher and marketplace checks agree with git's."""
    from skill_seekers.mcp.tools.workflow_tools import _validate_name
    from skill_seekers.services.git_repo import validate_path_segment as via_git
    from skill_seekers.services.marketplace_publisher import MarketplacePublisher

    assert via_git is validate_path_segment
    for bad in (".git", "a\x00b", "../x"):
        with pytest.raises(ValueError):
            _validate_name(bad)
        with pytest.raises(ValueError):
            MarketplacePublisher._validate_skill_name(bad)


def test_resolve_within_accepts_the_base_and_children(tmp_path):
    base = tmp_path / "configs"
    base.mkdir()
    assert resolve_within(base, base) == base.resolve()
    nested = base / "team"
    assert resolve_within(base, nested) == nested.resolve()


def test_resolve_within_rejects_absolute_escape_and_prefix_lookalikes(tmp_path):
    base = tmp_path / "configs"
    base.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    with pytest.raises(ValueError, match="must stay inside"):
        resolve_within(base, outside)
    lookalike = tmp_path / "configs_evil"
    lookalike.mkdir()
    with pytest.raises(ValueError, match="must stay inside"):
        resolve_within(base, lookalike)


def test_resolve_within_rejects_parent_traversal(tmp_path, monkeypatch):
    root = tmp_path / "proj"
    base = root / "configs"
    base.mkdir(parents=True)
    monkeypatch.chdir(root)
    with pytest.raises(ValueError, match="must stay inside"):
        resolve_within(base, "configs/nested/../../outside")


def test_resolve_within_rejects_symlink_that_leaves_the_base(tmp_path):
    base = tmp_path / "configs"
    base.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    link = base / "escape"
    link.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="must stay inside"):
        resolve_within(base, link)


def test_resolve_within_allows_symlink_that_stays_inside(tmp_path):
    base = tmp_path / "configs"
    real = base / "real"
    real.mkdir(parents=True)
    link = base / "link"
    link.symlink_to(real, target_is_directory=True)
    assert resolve_within(base, link) == real.resolve()


def test_resolve_config_output_keeps_default_and_nested_destinations(tmp_path, monkeypatch):
    root = tmp_path / "proj"
    (root / "configs").mkdir(parents=True)
    monkeypatch.chdir(root)

    default = resolve_config_output("configs", "react")
    nested = resolve_config_output("configs/team", "react")

    assert default == (root / "configs" / "react.json").resolve()
    assert nested == (root / "configs" / "team" / "react.json").resolve()


def test_resolve_config_output_rejects_escaped_filename_symlink(tmp_path, monkeypatch):
    root = tmp_path / "proj"
    configs = root / "configs"
    configs.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    target = outside / "react.json"
    target.write_text("{}", encoding="utf-8")
    (configs / "react.json").symlink_to(target)
    monkeypatch.chdir(root)

    with pytest.raises(ValueError, match="must stay inside"):
        resolve_config_output("configs", "react")
    assert target.read_text(encoding="utf-8") == "{}"


def test_resolve_config_output_rejects_unsafe_config_name(tmp_path, monkeypatch):
    root = tmp_path / "proj"
    (root / "configs").mkdir(parents=True)
    monkeypatch.chdir(root)
    with pytest.raises(ValueError, match="single path segment"):
        resolve_config_output("configs", "../outside")
