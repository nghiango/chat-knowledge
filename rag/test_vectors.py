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
                patch.object(vectors, "embed", return_value=[b"\x01" * 1536]) as embed:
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
