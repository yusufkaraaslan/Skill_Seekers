import json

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
