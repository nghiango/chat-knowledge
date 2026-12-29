import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sections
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
