import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import evaluate_models
import vectors


class BenchmarkTests(unittest.TestCase):
    def test_sample_excludes_stale_revisions_and_preserves_index(self):
        data = b'[{"index":0,"page":1,"text":"Java Memory Model"}]'
        with tempfile.TemporaryDirectory() as tmp, patch.object(vectors, "ROOT", Path(tmp)), \
                patch.object(vectors, "embed", return_value=[bytes(4 * vectors.DIM)]):
            root = Path(tmp)
            for doc in ("current", "stale"):
                folder = root / doc
                folder.mkdir()
                (folder / "content").touch()
                (folder / "name").write_text("test.txt")
                (folder / "chunks.json").write_bytes(data if doc == "current" else b"[]")
                vectors.index(doc, data)
            before = (root / vectors.DATABASE).read_bytes()
            self.assertEqual(evaluate_models.sample(root), {"current": hashlib.sha256(data).hexdigest()})
            with patch("evaluate_advanced.benchmark", return_value={"runs": {"auto": {}}}), \
                    patch("evaluate_models.resources", return_value={}):
                report = evaluate_models.embedding()
            self.assertEqual(report["chunks"], 1)
            self.assertEqual(vectors.ROOT, root)
            self.assertEqual(before, (root / vectors.DATABASE).read_bytes())
            self.assertNotIn("Java Memory Model", str(report))

    def test_mismatched_samples_are_rejected(self):
        with patch("subprocess.check_output", side_effect=[b'{"sample":"a"}', b'{"sample":"b"}']):
            with self.assertRaisesRegex(ValueError, "Library changed"):
                evaluate_models.compare()
