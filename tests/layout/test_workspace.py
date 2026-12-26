"""Regression tests for the working tree, independent of the frozen experiment suite."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from minifact.workspace import check, inventory, prepare


class ReplayTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.dest = self.root / "view"
        self.folder = self.root / "configs"
        self.folder.mkdir()
        self.source = self.folder / "sample"
        self.source.write_bytes(b"frozen\r\n")
        self.digest = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.moves = self.folder / "replay.json"
        self.manifest = self.folder / "replay.sha256"
        self.moves.write_text('{"moves": {"stage": "configs"}}', encoding="utf-8")
        self.manifest.write_text(f"{self.digest}  stage/sample\n", encoding="utf-8")

    def test_byte_identity_and_isolation(self):
        (self.folder / "local").write_bytes(b"local")
        self.assertEqual(prepare(self.dest, self.root), 1)
        self.assertEqual(list((self.dest / "stage").iterdir()), [self.dest / "stage/sample"])
        copy = self.dest / "stage/sample"
        self.assertEqual(copy.read_bytes(), self.source.read_bytes())
        copy.write_bytes(b"changed")
        self.assertEqual(self.source.read_bytes(), b"frozen\r\n")
        self.assertEqual(check(self.root), 1)

    def test_existing_directory_is_never_reused(self):
        self.dest.mkdir()
        with self.assertRaises(FileExistsError):
            prepare(self.dest, self.root)

    def test_bad_digest_does_not_publish_partial_tree(self):
        self.source.write_bytes(b"frozen\n")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            prepare(self.dest, self.root)
        self.assertFalse(self.dest.exists())
        self.assertEqual(list(self.root.glob(".replay-*")), [])

    def test_missing_source(self):
        self.source.unlink()
        with self.assertRaises(FileNotFoundError):
            check(self.root)

    def test_bad_paths(self):
        for name in ("../other", "stage/../sample", "C:/other", "/etc", "stage\\file",
                     ".git/config", "./foo", "stage//sample"):
            with self.subTest(name=name):
                self.manifest.write_text(f"{self.digest}  {name}\n", encoding="utf-8")
                with self.assertRaises(ValueError):
                    prepare(self.dest, self.root)
                self.assertFalse(self.dest.exists())
        self.manifest.write_text(f"{self.digest}  stage/sample\n", encoding="utf-8")
        self.moves.write_text('{"moves": {"stage": "../other"}}', encoding="utf-8")
        with self.assertRaises(ValueError):
            check(self.root)

    def test_duplicate_manifest_path(self):
        self.manifest.write_text(f"{self.digest}  stage/sample\n" * 2, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            prepare(self.dest, self.root)
        self.assertFalse(self.dest.exists())

    def test_release_scope(self):
        files = {path.as_posix(): src for path, src, _ in inventory()}
        self.assertEqual(len(files), 2130)
        self.assertEqual(files["config.json"], ROOT / "configs/config.json")
        self.assertEqual(files["minifact.py"], ROOT / "src/minifact/claims/minifact.py")
        self.assertEqual(files["repair_study/verify.py"], ROOT / "experiments/repair_study/verify.py")
        self.assertEqual(files["requirements-data.txt"], ROOT / "requirements/data.txt")
        self.assertFalse(list(ROOT.glob("*.py")))
        self.assertFalse(list(ROOT.glob("*_study")))

    def test_notebook_still_pins_the_original_experiment(self):
        original = json.loads((ROOT / "experiments/archive/controlled_comparison.ipynb.txt")
                              .read_text("utf-8"))
        live = json.loads((ROOT / "notebooks/controlled_comparison.ipynb").read_text("utf-8"))
        def code(notebook):
            return [cell["source"] for cell in notebook["cells"] if cell["cell_type"] == "code"]
        self.assertTrue(code(original))
        self.assertEqual(code(original), code(live))
        for cell in code(live):
            compile("".join(cell), "controlled_comparison.ipynb", "exec")
