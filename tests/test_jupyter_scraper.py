"""Jupyter Markdown cells retain examples when converted to a skill."""

import pytest

from skill_seekers.cli.jupyter_scraper import JupyterToSkillConverter


@pytest.mark.parametrize("fence", ["```", "~~~", "````"])
def test_headings_after_a_fenced_example_still_start_sections(fence):
    converter = JupyterToSkillConverter({"name": "demo"})
    code = "### This is a Python comment\nprint(42)"
    source = f"{fence}python\n{code}\n{fence}\n# Next\nBody"

    pages = converter._parse_markdown_cell(source, 0, [], "demo.ipynb")

    assert [page["heading"] for page in pages] == ["", "Next"]
    assert pages[0]["headings"] == []
    assert pages[0]["code_samples"][0]["code"] == code
    assert pages[1]["text"] == "Body"


def test_inline_backticks_do_not_hide_the_next_heading():
    converter = JupyterToSkillConverter({"name": "demo"})
    source = "```inline `example` here```\n# Next\nBody"

    intro, following = converter._parse_markdown_cell(source, 0, [], "demo.ipynb")

    assert intro["text"] == "```inline `example` here```"
    assert intro["code_samples"] == []
    assert following["heading"] == "Next"


def test_nested_example_stays_fenced_in_the_skill_and_reference(tmp_path):
    nbformat = pytest.importorskip("nbformat")
    notebook = tmp_path / "demo.ipynb"
    example = "````markdown\n# Setup\n```python\n# Run once\nprint(42)\n```\n````"
    cell = nbformat.v4.new_markdown_cell(f"# Demo\n\n{example}\n\n## Result\nDone.")
    nbformat.write(nbformat.v4.new_notebook(cells=[cell]), notebook)
    output = tmp_path / "skill"
    converter = JupyterToSkillConverter(
        {"name": "demo", "notebook_path": str(notebook), "output_dir": str(output)}
    )

    assert converter.run() == 0

    assert example in (output / "SKILL.md").read_text(encoding="utf-8")
    assert example in (output / "references" / "demo.md").read_text(encoding="utf-8")
