"""Tests for MarkdownCleaner, which cleans README text for generated skills."""

from skill_seekers.cli.markdown_cleaner import MarkdownCleaner


class TestRemoveHtmlTags:
    def test_html_wrappers_and_comments_are_removed(self):
        text = (
            '<p align="center"><img src="logo.png" alt="a > b" /></p>\n'
            "<!DOCTYPE html><!-- badges -->\n# Title <b>bold</b>\n\nBody<br/>text"
        )

        assert MarkdownCleaner.remove_html_tags(text) == "# Title bold\n\nBodytext"

    def test_generics_and_includes_in_fenced_code_are_kept(self):
        """A README quick start with Rust and C++ samples lost every <...> in the code."""
        text = (
            "# Usage\n\n"
            "```rust\nlet v: Vec<String> = Vec::new();\n```\n\n"
            "```cpp\n#include <vector>\nstd::map<int, std::string> m;\n```"
        )

        assert MarkdownCleaner.remove_html_tags(text) == text

    def test_html_comment_inside_fenced_code_is_kept(self):
        text = "```html\n<!-- footer -->\n<div>x</div>\n```"

        assert MarkdownCleaner.remove_html_tags(text) == text

    def test_inline_code_is_kept(self):
        text = "Call `Option<Box<T>>` or `<kbd>` from `main`."

        assert MarkdownCleaner.remove_html_tags(text) == text

    def test_comparison_operators_and_autolinks_are_kept(self):
        text = "Works if a < b and c > d. See <https://example.com/docs> or <me@example.com>."

        assert MarkdownCleaner.remove_html_tags(text) == text

    def test_tags_outside_code_are_removed_next_to_code(self):
        text = "<details><summary>Install</summary>\n\n```sh\npip install x<2\n```\n</details>"

        assert MarkdownCleaner.remove_html_tags(text) == "Install\n\n```sh\npip install x<2\n```"


class TestExtractFirstSection:
    def test_quick_start_keeps_generic_types(self):
        sections = "".join(f"## Section {n}\n\n{'filler text ' * 30}\n\n" for n in range(2, 6))
        readme = f"# Lib\n\n```ts\nconst xs: Array<string> = [];\n```\n\n{sections}"

        result = MarkdownCleaner.extract_first_section(readme, max_chars=400)

        assert "const xs: Array<string> = [];" in result
