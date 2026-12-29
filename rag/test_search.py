import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import vectors


class SearchTests(unittest.TestCase):
    def test_ranking_and_sources(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(vectors, "ROOT", Path(tmp)), \
                patch.object(vectors, "embed") as embed:
            self.assertEqual(vectors.search("test", 5), [])
            embed.assert_not_called()
            for name, values in [("first", [1, 0]), ("second", [0, 1])]:
                folder = Path(tmp) / name
                folder.mkdir()
                (folder / "name").write_text(name + ".pdf")
                (folder / "content").touch()
                data = json.dumps([dict(index=0, page=3, text=name)]).encode()
                (folder / "chunks.json").write_bytes(data)
                embed.return_value = [vectors.sqlite_vec.serialize_float32(values + [0] * (vectors.DIM - 2))]
                vectors.index(name, data)
            hits = vectors.search("test", 5)
            self.assertEqual([h["documentId"] for h in hits], ["second", "first"])
            self.assertEqual(hits[0], dict(documentId="second", filename="second.pdf", relativeFolder="",
                                          chunkIndex=0, page=3, text="second", score=1))
            (folder / "chunks.json").write_bytes(b"[]")
            self.assertEqual(vectors.search("test", 1)[0]["documentId"], "first")
            (Path(tmp) / "first/content").unlink()
            self.assertEqual(vectors.search("test", 5), [])
