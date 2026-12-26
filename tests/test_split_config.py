import json

import pytest

from skill_seekers.cli.generate_router import RouterGenerator
from skill_seekers.cli.split_config import ConfigSplitter


def test_category_split_keeps_each_category_url_patterns_separate(tmp_path):
    config_path = tmp_path / "docs.json"
    config_path.write_text(
        json.dumps(
            {
                "name": "docs",
                "base_url": "https://example.com/",
                "selectors": {},
                "url_patterns": {"include": ["/docs/"], "exclude": []},
                "categories": {"api": ["/api/"], "guide": ["/guide/"], "other": ["intro"]},
            }
        ),
        encoding="utf-8",
    )
    splitter = ConfigSplitter(str(config_path), "category")

    includes = {c["name"]: sorted(c["url_patterns"]["include"]) for c in splitter.split()}

    assert includes == {
        "docs-api": ["/api/", "/docs/"],
        "docs-guide": ["/docs/", "/guide/"],
        "docs-other": ["/docs/"],
    }
    assert splitter.config["url_patterns"]["include"] == ["/docs/"]


@pytest.mark.parametrize("base", [[], ["/docs/"]])
def test_routers_cover_every_category(tmp_path, base):
    config_path = tmp_path / "docs.json"
    config_path.write_text(
        json.dumps(
            {
                "name": "docs",
                "base_url": "https://example.com/",
                "selectors": {},
                "url_patterns": {"include": base, "exclude": ["/old/"]},
                "categories": {"api": ["/api/"], "guide": ["/guide/", "/api/"]},
            }
        ),
        encoding="utf-8",
    )
    splitter = ConfigSplitter(str(config_path), "router")

    router, *children = splitter.split()
    paths = splitter.save_configs(children, tmp_path / "split")
    generated = RouterGenerator([str(p) for p in paths]).create_router_config()

    expected = sorted([*base, "/api/", "/guide/"])
    for config in (router, generated):
        assert sorted(config["url_patterns"]["include"]) == expected
        assert config["url_patterns"]["exclude"] == ["/old/"]


def test_routers_stay_unrestricted_if_a_category_is(tmp_path):
    config_path = tmp_path / "docs.json"
    config_path.write_text(
        json.dumps(
            {
                "name": "docs",
                "base_url": "https://example.com/",
                "selectors": {},
                "url_patterns": {"include": [], "exclude": ["/old/"]},
                "categories": {"api": ["/api/"], "other": ["intro"]},
            }
        ),
        encoding="utf-8",
    )
    splitter = ConfigSplitter(str(config_path), "router")

    router, *children = splitter.split()
    paths = splitter.save_configs(children, tmp_path / "split")
    generated = RouterGenerator([str(p) for p in paths]).create_router_config()

    for config in (router, generated):
        assert config["url_patterns"] == {"include": [], "exclude": ["/old/"]}
