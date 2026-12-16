"""Lists and tables on a documentation page must reach the body blocks."""

import json
from pathlib import Path

import pytest

from skill_seekers.cli.doc_scraper import DocToSkillConverter
from skill_seekers.cli.html_parsing import parse_html

URL = "https://example.com/config/"
CONFIG = {"name": "test", "base_url": "https://example.com/", "selectors": {"main_content": "main"}}
HTML = """<html><head><title>Config</title></head><body><main>
<h1>Configuration</h1>
<p>The client reads the following settings from the environment:</p>
<ul>
  <li><code>API_KEY</code> - required</li>
  <li><code>TIMEOUT</code> - seconds
    <ol><li>Use 0 to wait forever</li><li>Must be an integer</li></ol>
  </li>
</ul>
<h2>Options</h2>
<table>
  <thead><tr><th>Option</th><th>Default</th></tr></thead>
  <tbody>
    <tr><td>retries</td><td>3</td></tr>
    <tr><td>mode</td><td>a|b</td></tr>
  </tbody>
</table>
</main></body></html>"""

LIST = (
    "- API_KEY - required\n- TIMEOUT - seconds\n  1. Use 0 to wait forever\n  2. Must be an integer"
)
TABLE = "| Option | Default |\n| --- | --- |\n| retries | 3 |\n| mode | a\\|b |"


@pytest.fixture
def converter(tmp_path: Path) -> DocToSkillConverter:
    conv = DocToSkillConverter(CONFIG, dry_run=True)
    conv.skill_dir = str(tmp_path)
    (tmp_path / "references").mkdir()
    return conv


def _pages(converter: DocToSkillConverter, html: str = HTML) -> list[dict]:
    return [
        converter.extract_content(parse_html(html, context="fixture"), URL),
        converter._extract_html_as_markdown(html, URL),
    ]


def test_lists_and_tables_become_text_blocks(converter: DocToSkillConverter) -> None:
    for page in _pages(converter):
        texts = [b["text"] for b in page["body_blocks"] if b["type"] == "text"]
        assert texts == [
            "The client reads the following settings from the environment:",
            LIST,
            TABLE,
        ]
        assert LIST in page["content"]
        assert TABLE in page["content"]


def test_heading_before_table_is_kept(converter: DocToSkillConverter) -> None:
    page = _pages(converter)[0]
    page["title"] = "Config"
    converter.create_reference_file("config", [page])
    out = (Path(converter.skill_dir) / "references" / "config.md").read_text(encoding="utf-8")
    assert out.index("Options") < out.index("| retries | 3 |")


def test_paragraphs_inside_list_items_are_not_repeated(converter: DocToSkillConverter) -> None:
    html = "<main><ul><li><p>First item with a long enough paragraph</p></li></ul></main>"
    for page in _pages(converter, html):
        assert [b["text"] for b in page["body_blocks"]] == [
            "- First item with a long enough paragraph"
        ]


def test_list_holding_code_keeps_its_code_block(converter: DocToSkillConverter) -> None:
    html = (
        "<main><ol><li><p>Install the package with pip:</p>"
        "<pre><code class='language-bash'>pip install example-package</code></pre></li></ol></main>"
    )
    for page in _pages(converter, html):
        assert [b["type"] for b in page["body_blocks"]] == ["text", "code"]
        assert page["code_samples"][0]["code"] == "pip install example-package"


@pytest.mark.parametrize(
    ("markup", "expected"),
    [
        (
            "<ol start='6'><li>Configure</li><li>Start<pre><code>run --new</code></pre></li><li>Finish</li></ol>",
            ["6. Configure", "7. Start", "run --new", "8. Finish"],
        ),
        (
            "<table><tr><th>Field</th><th>Example</th></tr><tr><td>ENV_NAME</td><td><pre><code>check --env</code></pre></td></tr><tr><td>PORT</td><td>8080</td></tr></table>",
            ["Field", "ENV_NAME", "check --env", "PORT", "8080"],
        ),
        ("<ol start='5'><li value='7'>Check</li><li>Finish</li></ol>", ["7. Check", "8. Finish"]),
        ("<ul><li>API_KEY</li></ul>", ["API_KEY"]),
        (
            "<ul><li><p>First value.</p><p>Second value.</p></li></ul>",
            ["First value. Second value."],
        ),
    ],
)
def test_saved_mixed_references(converter, tmp_path, markup, expected):
    """Verify persisted pages as well as the Markdown seen by a retrieval client."""
    converter.data_dir = str(tmp_path)
    (tmp_path / "pages").mkdir()
    for page in _pages(converter, f"<main><h2>Settings</h2>{markup}</main>"):
        page["title"] = "Demo"
        converter.save_page(page)
        (path,) = (tmp_path / "pages").glob("*.json")
        saved = json.loads(path.read_text(encoding="utf-8"))
        path.unlink()
        converter.create_reference_file("config", [saved])
        text = (tmp_path / "references/config.md").read_text(encoding="utf-8")
        assert all(text.count(item) == 1 for item in expected)
        positions = [text.index(item) for item in expected]
        assert positions == sorted(positions)
        assert len(saved["code_samples"]) == markup.count("<pre>")
