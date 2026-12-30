import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sections
import hierarchy
import vectors
from parser import parse


class SectionTests(unittest.TestCase):
    def test_legacy_overlap_and_sibling_boundary(self):
        source = "# Guide\n## Cache\n" + "Cache line.\n" * 92 + "## Network\nUnrelated material."
        chunks = parse(source.encode(), "txt")
        doc = sections.Document(chunks)
        self.assertEqual(doc.text, source)
        path, text, start, end = doc.locate(0, {"cache"})
        self.assertEqual((path, start, end), ("Guide › Cache", 0, 1))
        self.assertNotIn("Network", text)
        self.assertEqual(text.count("Cache line."), 92)
        self.assertEqual(doc.locate(1, {"network"}, "Unrelated material.")[0], "Guide › Network")

    def test_fresh_index_context_and_revision(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(vectors, "ROOT", Path(tmp)), \
                patch.object(vectors, "embed") as embed:
            directory = Path(tmp) / "one"
            directory.mkdir()
            source = b"# Notes\n## Memory\n" + b"Shared writes.\n" * 120 + b"## Other\nUnrelated."
            chunks = parse(source, "md")
            data = json.dumps(chunks).encode()
            (directory / "name").write_text("guide.md")
            (directory / "content").write_bytes(source)
            (directory / "chunks.json").write_bytes(data)
            vector = vectors.sqlite_vec.serialize_float32([1.] + [0.] * (vectors.DIM-1))
            embed.side_effect = lambda texts: [vector] * len(texts)
            vectors.index("one", data)
            self.assertTrue(any("Notes › Memory" in t for t in embed.call_args.args[0]))
            hits = vectors.search("How are shared writes handled?", 5)
            hit = next(h for h in hits if h["section"] == "Notes › Memory" and "Shared" in h["text"])
            self.assertNotIn("Unrelated", hit["text"])
            self.assertGreater(hit["contextEnd"], hit["contextStart"])
            (directory / "chunks.json").write_text("[]")
            self.assertEqual(vectors.search("How are shared writes handled?", 5), [])

    def test_use_cases_across_chunks_in_both_engines(self):
        import answers
        import agent
        source = (b"# Redis\nRedis use cases. Redis cases. Redis cases.\n## Redis Use Cases: Examples\n### Setup\n"
                  b"```md\n### 1. Fenced title\n```\n### 1. Shared sessions\n"
                  b"Some details.\n" + b"Details.\n" * 180 +
                  b"### 2. Leaderboards\n### 3. Rate limiting\n## Other\n### 3. Unrelated\n")
        with tempfile.TemporaryDirectory() as tmp, patch.object(vectors, "ROOT", Path(tmp)), \
                patch.object(vectors, "embed") as embed:
            directory = Path(tmp) / "redis"
            directory.mkdir()
            data = json.dumps(parse(source, "md")).encode()
            (directory / "name").write_text("concepts.md")
            (directory / "collection").write_text("study")
            (directory / "content").write_bytes(source)
            (directory / "chunks.json").write_bytes(data)
            vector = vectors.sqlite_vec.serialize_float32([1.] + [0.] * (vectors.DIM-1))
            embed.side_effect = lambda texts: [vector] * len(texts)
            vectors.index("redis", data)
            for engine, query in [(agent, "Redis Use cases"), (answers, "What are the use cases for Redis?")]:
                result = engine.answer(query, 1, collection="study")
                self.assertEqual(result["answer"].splitlines()[2:], ["1. Shared sessions", "2. Leaderboards", "3. Rate limiting"])
                hit, = result["sources"]
                self.assertGreater(hit["contextEnd"], hit["contextStart"])
                self.assertNotIn("Fenced", hit["text"])
            self.assertEqual(vectors.search("Redis Use cases", 1, collection="other"), [])
            self.assertFalse(hierarchy.request("How do Redis use cases work?"))
            (directory / "chunks.json").write_text("[]")
            self.assertEqual(vectors.search("Redis Use cases", 1), [])

    def test_cached_pages_reindex_and_remove(self):
        import answers
        import agent
        with tempfile.TemporaryDirectory() as tmp, patch.object(vectors, "ROOT", Path(tmp)), \
                patch.object(vectors, "embed") as embed:
            vector = vectors.sqlite_vec.serialize_float32([1.] + [0.] * (vectors.DIM-1))
            embed.side_effect = lambda texts: [vector] * len(texts)

            def store(name, heading, count):
                directory = Path(tmp) / name
                directory.mkdir(exist_ok=True)
                source = (heading + "\n" + "".join(f"- {name} {i}\n" for i in range(count))).encode()
                data = json.dumps(parse(source, "md")).encode()
                (directory / "name").write_text("notes.md")
                (directory / "content").write_bytes(source)
                (directory / "chunks.json").write_bytes(data)
                vectors.index(name, data)

            store("one", "# Queue features", 43)
            store("two", "# Queue\n## Features", 100)
            with patch.object(hierarchy, "document_map", side_effect=AssertionError("cache miss")):
                for engine in (answers, agent):
                    result = engine.answer("Queue features page 2", 1)
                    self.assertIn("one 42", result["answer"])
                    self.assertNotIn("two 42", result["answer"])
                    self.assertEqual(result["sources"][0]["sectionPage"], 2)
                    self.assertIsNone(engine.answer("Queue features page 3", 1)["answer"])
            store("one", "# Queue features", 3)
            self.assertEqual(vectors.search("Queue features page 2", 1), [])
            vectors.remove("one")
            self.assertFalse(any(k[:2] == (Path(tmp), "one") for k in vectors._MAPS))
            self.assertEqual(vectors.search("Queue features", 1)[0]["documentId"], "two")
            vectors.remove("two")
