import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import chunking
import evaluate_chunking
import sections
import vectors
from parser import parse


class ChunkingTests(unittest.TestCase):
    def test_topic_change_beats_later_continuation(self):
        first = "Kafka producer partitions offsets. " * 18 + "\n\n"
        second = "Redis cache expiry eviction. " * 8 + "\n\n"
        text = first + second + "Redis cache expiry eviction. " * 40
        self.assertEqual(chunking.cut(text, 0, 1000, len(text)), len(first))
        chunks = parse(text.encode(), "txt")
        self.assertEqual(chunks[0]["text"] + "".join(c["text"][150:] for c in chunks[1:]), text.strip())

    def test_examples_and_tables_keep_captions(self):
        for block in ["```mermaid\ngraph LR\n" + "A --> B\n" * 50 + "```",
                      "~~~java\n" + "cache.get(key);\n" * 58 + "~~~",
                      "| Name | Value |\n|---|---|\n" + "| alpha | beta |\n" * 65]:
            sample = "Working example:\n\n" + block
            text = "# Guide\n" + "Cache is a key value store. " * 30 + "\n\n" + sample + "\n## Next\nEnd"
            chunks = parse(text.encode(), "md")
            self.assertTrue(any(sample in c["text"] for c in chunks))
            self.assertEqual("".join(c["text"] for c in chunks), text)

    def test_large_table_keeps_rows_and_index_only_header(self):
        header = "| Operation | Meaning |"
        text = "# Reference\n" + header + "\n|---|---|\n" + "".join(
            f"| op{i} | complete explanation |\n" for i in range(200))
        chunks = parse(text.encode(), "md")
        self.assertEqual("".join(c["text"] for c in chunks), text.strip())
        self.assertTrue(all(c["text"].endswith("\n") for c in chunks[:-1]))
        self.assertEqual(chunks[-1]["context"], header)
        self.assertIn(header, vectors.indexed_text(chunks[-1]))
        self.assertNotIn(header, chunks[-1]["text"])

    def test_parent_span_and_hint_exclude_sibling(self):
        intro = "These entries describe the cache interface."
        text = "# Guide\n## Cache\n" + intro + "\n" + "Cached data.\n"*150 + "## Other\nForeign text"
        chunks = parse(text.encode(), "md")
        index = next(i for i, c in enumerate(chunks) if c.get("context") == intro)
        doc = sections.Document(chunks)
        path, passage, lo, hi = doc.locate(index, {"cached"})
        self.assertEqual(path, "Guide › Cache")
        self.assertEqual(passage, "".join(c["text"] for c in chunks[lo:hi+1]))
        self.assertNotIn("Foreign", passage)
        self.assertLessEqual(len(passage), chunking.PARENT)
        self.assertLess(lo, hi)
        chunks[index]["parentEnd"] = len(chunks)-1
        self.assertNotIn("Foreign", sections.Document(chunks).locate(index, {"cached"})[1])

    def test_same_parent_returns_once_and_backfills_other_section(self):
        text = "# Cache\n" + "Cache explanation.\n"*108 + "# Archive\nArchive explanation."
        chunks = parse(text.encode(), "md")
        with tempfile.TemporaryDirectory() as tmp, patch.object(vectors, "ROOT", Path(tmp)), \
                patch.object(vectors, "embed", side_effect=lambda texts: [bytes(4*vectors.DIM)]*len(texts)), \
                patch.object(vectors.retrieval, "select", side_effect=lambda db, rows, ids, q, n, *args:
                             sorted(rows, key=lambda r: r["chunkIndex"])[:n]):
            directory = Path(tmp) / "sample"
            directory.mkdir()
            data = json.dumps(chunks).encode()
            (directory / "name").write_text("test.md")
            (directory / "content").write_text(text)
            (directory / "chunks.json").write_bytes(data)
            vectors.index("sample", data)
            hits = vectors.search("How does caching work?", 2)
            self.assertEqual([h["section"] for h in hits], ["Cache", "Archive"])
            self.assertGreater(hits[0]["contextEnd"], hits[0]["contextStart"])

    def test_benchmark_requires_identical_sample(self):
        with patch.object(evaluate_chunking, "embedding", side_effect=[{"sample": "a"}, {"sample": "b"}]):
            with self.assertRaises(ValueError):
                evaluate_chunking.compare()

    def test_transient_embedding_timeout_retries_and_preserves_previous_revision(self):
        from urllib.error import URLError
        data = b'[{"index":0,"page":null,"text":"first"}]'
        with tempfile.TemporaryDirectory() as tmp, patch.object(vectors, "ROOT", Path(tmp)):
            with patch.object(vectors, "embed", side_effect=[URLError(TimeoutError()), [bytes(4*vectors.DIM)]]):
                self.assertEqual(vectors.index("one", data)["count"], 1)
            with patch.object(vectors, "embed", side_effect=TimeoutError()) as embed:
                with self.assertRaises(TimeoutError):
                    vectors.index("one", data.replace(b"first", b"second"))
                self.assertEqual(embed.call_count, 2)
            self.assertEqual(vectors.status("one", vectors.hashlib.sha256(data).hexdigest())["count"], 1)
