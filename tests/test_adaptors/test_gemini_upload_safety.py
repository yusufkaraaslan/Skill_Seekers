#!/usr/bin/env python3
"""
Tests that Gemini upload only extracts and uploads files inside the package
"""

import io
import sys
import tarfile
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from skill_seekers.cli.adaptors import get_adaptor


def _fake_genai():
    genai = types.ModuleType("google.generativeai")
    genai.configure = MagicMock()
    genai.upload_file = MagicMock(return_value=MagicMock())
    google = types.ModuleType("google")
    google.generativeai = genai
    return {"google": google, "google.generativeai": genai}, genai


def _add_file(tar, name, data=b"# content"):
    info = tarfile.TarInfo(name)
    info.size = len(data)
    tar.addfile(info, io.BytesIO(data))


class TestGeminiUploadSafety(unittest.TestCase):
    def setUp(self):
        self.adaptor = get_adaptor("gemini")
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.secret = self.root / "secret.txt"
        self.secret.write_text("host secret")

    def tearDown(self):
        self.tmp.cleanup()

    def _upload(self, package_path):
        modules, genai = _fake_genai()
        with patch.dict(sys.modules, modules):
            result = self.adaptor.upload(package_path, "AIzaSyTest")
        return result, genai

    def test_symlinked_instructions_are_rejected(self):
        package = self.root / "evil-gemini.tar.gz"
        with tarfile.open(package, "w:gz") as tar:
            link = tarfile.TarInfo("system_instructions.md")
            link.type = tarfile.SYMTYPE
            link.linkname = str(self.secret)
            tar.addfile(link)

        result, genai = self._upload(package)

        self.assertFalse(result["success"])
        self.assertIn("Unsafe entry", result["message"])
        genai.upload_file.assert_not_called()

    def test_path_traversal_entry_is_rejected(self):
        package = self.root / "pkg" / "evil-gemini.tar.gz"
        package.parent.mkdir()
        with tarfile.open(package, "w:gz") as tar:
            _add_file(tar, "system_instructions.md")
            _add_file(tar, "../../escaped.md")

        result, genai = self._upload(package)

        self.assertFalse(result["success"])
        self.assertIn("outside the package", result["message"])
        genai.upload_file.assert_not_called()
        self.assertFalse((self.root / "escaped.md").exists())

    def test_packager_converts_hard_links_and_rejects_symlinks(self):
        skill = self.root / "example"
        refs = skill / "references"
        refs.mkdir(parents=True)
        (skill / "SKILL.md").write_text("# Example", encoding="utf-8")
        guide = refs / "guide.md"
        guide.write_text("# Reuse", encoding="utf-8")
        alias = refs / "copy.md"
        try:
            alias.hardlink_to(guide)
        except OSError:
            self.skipTest("Filesystem does not support hard links")
        output = self.root / "archives"
        output.mkdir()
        package = self.adaptor.package(skill, output)
        with tarfile.open(package, "r:gz") as archive:
            self.assertTrue(all(m.isfile() or m.isdir() for m in archive))
        result, sdk = self._upload(package)
        self.assertTrue(result["success"])
        self.assertEqual(sdk.upload_file.call_count, 3)
        original = package.read_bytes()
        alias.unlink()
        try:
            alias.symlink_to(guide)
        except OSError:
            self.skipTest("Filesystem does not support symbolic links")
        with self.assertRaisesRegex(ValueError, "symbolic links"):
            self.adaptor.package(skill, output)
        self.assertEqual(package.read_bytes(), original)

    def test_packaged_skill_still_uploads(self):
        skill_dir = self.root / "test-skill"
        (skill_dir / "references").mkdir(parents=True)
        (skill_dir / "SKILL.md").write_text("# Test Skill")
        (skill_dir / "references" / "guide.md").write_text("# Guide")
        output_dir = self.root / "output"
        output_dir.mkdir()
        package = self.adaptor.package(skill_dir, output_dir)

        result, genai = self._upload(package)

        self.assertTrue(result["success"], result["message"])
        uploaded = [Path(call.kwargs["path"]).name for call in genai.upload_file.call_args_list]
        self.assertIn("system_instructions.md", uploaded)
        self.assertIn("guide.md", uploaded)


if __name__ == "__main__":
    unittest.main()
