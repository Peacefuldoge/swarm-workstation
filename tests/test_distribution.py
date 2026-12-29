"""Check offline installation and the exact contents of the distribution."""
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import install


class Distribution(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.home = Path(scratch.name) / "test home"
        self.parts = install.payload()

    def test_install_and_update(self):
        target, backup = install.install(self.home, self.parts)
        self.assertIsNone(backup)
        self.assertEqual(install.payload(target), self.parts)
        custom = target / "local-only.md"
        custom.write_text("local")
        with self.assertRaises(FileExistsError):
            install.install(self.home, self.parts)
        self.assertTrue(custom.exists())
        new, saved = install.install(self.home, self.parts, update=True)
        self.assertEqual(new, target)
        self.assertEqual((saved / "local-only.md").read_text(), "local")
        self.assertFalse(custom.exists())
        self.assertEqual(install.payload(target), self.parts)

    def test_rollback_on_failure(self):
        target, _ = install.install(self.home, self.parts)
        (target / "custom").write_text("preserve")
        rename = Path.rename

        def fail(source, dest):
            if source.name == install.NAME and dest == target:
                raise PermissionError("synthetic error")
            return rename(source, dest)

        with patch.object(Path, "rename", fail):
            with self.assertRaises(PermissionError):
                install.install(self.home, self.parts, update=True)
        self.assertEqual((target / "custom").read_text(), "preserve")

    def test_refuse_unrelated_directory(self):
        target = self.home / "skills" / install.NAME
        target.mkdir(parents=True)
        (target / "SKILL.md").write_text("name: other")
        with self.assertRaises(ValueError):
            install.install(self.home, self.parts, update=True)
        self.assertEqual((target / "SKILL.md").read_text(), "name: other")

    def test_only_runtime_files(self):
        target, _ = install.install(self.home, self.parts)
        (target / "current.json").write_text("private")
        (target / "cache.jsonl").write_text("private")
        extracted = install.payload(target)
        a, b = self.home / "a.zip", self.home / "b.zip"
        for p in (a, b):
            install.make_zip(p, extracted)
        self.assertEqual(a.read_bytes(), b.read_bytes())
        with self.assertRaises(FileExistsError):
            install.make_zip(a, extracted)
        with zipfile.ZipFile(a) as z:
            self.assertEqual(set(z.namelist()), {"native-swarm/" + n for n in install.FILES})
            for n, expected in self.parts.items():
                self.assertEqual(z.read("native-swarm/" + n), expected)

    def test_cli_respects_codex_home(self):
        result = subprocess.run([sys.executable, "-B", str(ROOT / "install.py")],
                                env={**os.environ, "CODEX_HOME": str(self.home)},
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(install.payload(self.home / "skills" / install.NAME), self.parts)


if __name__ == "__main__":
    unittest.main()
