import hashlib
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import vectors


class VectorTests(unittest.TestCase):
    def test_replace_and_rollback(self):
        data = b'[{"index":0,"page":2,"text":"hello"}]'
        revision = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as tmp, patch.object(vectors, "ROOT", Path(tmp)), \
                patch.object(vectors, "embed", return_value=[b"\x01" * (4 * vectors.DIM)]) as embed:
            vectors.index("one", data)
            vectors.index("two", data)
            vectors.index("one", data)
            self.assertEqual(vectors.status("one", "changed")["count"], 0)
            embed.return_value = [b"bad"]
            with self.assertRaises(vectors.sqlite3.Error):
                vectors.index("one", data)
            self.assertEqual(vectors.status("one", revision)["count"], 1)
            with closing(vectors.connect()) as db:
                rows = db.execute("SELECT page, chunk_index, content FROM vectors").fetchall()
                self.assertEqual(rows, [(2, 0, "hello")] * 2)

    def test_cleanup_both_stores(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(vectors, "ROOT", Path(tmp)):
            for size, name in vectors.MODELS.values():
                with patch.object(vectors, "DIM", size), closing(vectors.connect(name)) as db, db:
                    for doc in ("remove", "keep"):
                        db.execute("INSERT INTO vectors(embedding,document_id) VALUES (?,?)",
                                   (bytes(size * 4), doc))
            vectors.remove("remove")
            for _, name in vectors.MODELS.values():
                with closing(vectors.connect(name)) as db:
                    self.assertEqual(db.execute("SELECT document_id FROM vectors").fetchall(), [("keep",)])

    def test_fts_upgrade_replace_remove(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(vectors, "ROOT", Path(tmp)), \
                patch.object(vectors, "embed", return_value=[bytes(4 * vectors.DIM)]):
            vectors.index("one", b'[{"index":0,"page":1,"text":"before"}]')
            with closing(vectors.connect()) as db:
                db.execute("DROP TABLE passages")
            with closing(vectors.connect()) as db:
                self.assertEqual(db.execute("SELECT body FROM passages").fetchall(), [("before",)])
            vectors.index("one", b'[{"index":0,"page":1,"text":"after"}]')
            with closing(vectors.connect()) as db:
                self.assertEqual(db.execute("SELECT body FROM passages").fetchall(), [("after",)])
            vectors.remove("one")
            with closing(vectors.connect()) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM passages").fetchone(), (0,))

    def test_query_cache_reuses_embeddings_only(self):
        vectors.query_vector.cache_clear()
        self.addCleanup(vectors.query_vector.cache_clear)
        with patch.object(vectors, "embed", return_value=[b"sample"]) as embed:
            for _ in range(2):
                self.assertEqual(vectors.query_vector(vectors.MODEL, "repeat"), b"sample")
            embed.assert_called_once_with(["repeat"])
