import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import glossary
import retrieval
import vectors


class AdvancedTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.enterContext(patch.object(vectors, "ROOT", self.root))
        self.enterContext(patch.object(vectors, "embed", side_effect=lambda texts: [
            vectors.sqlite_vec.serialize_float32([1.] + [0.] * (vectors.DIM-1)) for _ in texts]))
        vectors.query_vector.cache_clear()
        self.addCleanup(vectors.query_vector.cache_clear)

    def add(self, key, texts, scope="study"):
        directory = self.root / key
        directory.mkdir(exist_ok=True)
        (directory / "content").touch()
        (directory / "collection").write_text(scope)
        (directory / "name").write_text(key + ".txt")
        data = json.dumps([dict(index=i, text=t, page=None) for i, t in enumerate(texts)]).encode()
        (directory / "chunks.json").write_bytes(data)
        vectors.index(key, data)

    def test_discovery_filters_and_migration(self):
        self.assertEqual(list(glossary.discover("Java Memory Model (JMM)")), [("JMM", "Java Memory Model")])
        self.assertFalse(list(glossary.discover("```\nJava Memory Model (JMM)\n```\nABC: Unknown phrase")))
        self.add("j", ["Java Memory Model (JMM)"])
        with closing(vectors.connect()) as db, db:
            db.execute("DROP TABLE glossary")
        with closing(vectors.connect()) as db:
            self.assertEqual(db.execute("SELECT term,document,chunk FROM glossary").fetchall(), [("JMM","j",0)])

    def test_scoped_glossary_abstains_on_ambiguity_and_stale_data(self):
        self.add("a", ["ABC: Abstract Base Class"])
        self.add("b", ["ABC: Alternate Basic Component"], "private")
        def lookup(scope):
            results = vectors.search("ABC examples", 5, collection=scope, diagnostics=True, stages={"multi"})
            return results[0]["scores"].get("glossary")
        self.assertIsNone(lookup(None))
        self.assertEqual(lookup("study")["documentId"], "a")
        (self.root/"b"/"chunks.json").write_text("[]")
        self.assertEqual(lookup(None)["documentId"], "a")
        self.add("a", ["Other notes."])
        self.assertIsNone(lookup(None))
        vectors.remove("b")
        with closing(vectors.connect()) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM glossary").fetchone()[0], 0)

    def test_semantic_deduplication_preserves_numeric_and_negative_changes(self):
        prefix = "Queue messages with a retry count are sent to the worker after "
        self.add("test", [prefix + "five seconds.", prefix + "five seconds. Retry.",
                          prefix + "10 seconds.", prefix + "five seconds. Never."])
        plain = vectors.search("worker", 5, stages=set())
        reduced = vectors.search("worker", 5, stages={"dedup"})
        self.assertGreater(len(plain), len(reduced))
        self.assertTrue(any("10" in h["text"] for h in reduced))
        self.assertTrue(any("Never" in h["text"] for h in reduced))

    def test_fusion_bonus_and_identifier_priority(self):
        self.add("one", ["INC-123 appears here.", "An unrelated heading."])
        self.add("two", ["Check INC-12 instead."])
        hits = vectors.search("INC-12", 3, diagnostics=True, stages=retrieval.OPTIONS)
        self.assertEqual(hits[0]["documentId"], "two")
        self.assertGreater(hits[0]["scores"]["documentBonus"], 0)
        self.assertNotIn("alternative", hits[0]["scores"])

    def test_evidence_budget(self):
        texts = ["Concise.", "First line.\n" * 2000, "x" * 9000]
        selected = retrieval.budget(texts, 100)
        self.assertLessEqual(sum(map(retrieval.estimate, selected)), 100)
        self.assertEqual(selected[0], texts[0])
        self.assertTrue(all(t and original.startswith(t) for original,t in zip(texts, selected)))

    def test_auto_respects_questions_and_scoped_shorthand(self):
        self.add("one", ["Java Memory Model (JMM) defines inter-thread visibility."])
        self.assertFalse(retrieval.active("What is Java?", {"auto"}))
        self.assertFalse(retrieval.active("Why does it work?\nEarlier answer", {"auto"}))
        self.assertFalse(retrieval.active("INC-56 status", {"auto"}))
        result, = vectors.search("JMM visibility", 5, stages={"auto"}, diagnostics=True)
        self.assertEqual(result["scores"]["alternative"], "Java Memory Model visibility")
        self.assertEqual(result["scores"]["glossary"]["documentId"], "one")

    def test_alternate_embedding_error_preserves_primary(self):
        self.add("one", ["Java Memory Model (JMM) defines inter-thread visibility."])
        with patch.object(vectors, "query_vector", side_effect=[
                vectors.sqlite_vec.serialize_float32([1.] + [0.] * (vectors.DIM-1)), TimeoutError()]):
            result, = vectors.search("JMM rules", 1, stages={"multi"})
        self.assertEqual(result["documentId"], "one")

    def test_agent_rewrites_are_independent(self):
        import agent
        with patch("vectors.search", return_value=[dict(text="Study queue access rules.", score=.72)]) as search, \
                patch("agent.decide", side_effect=[dict(query="queue documentation"),
                                                  dict(answer="", citations=[], next_query="")]):
            agent.answer("queue access rules", 5)
            self.assertIsNone(search.call_args_list[0].kwargs["stages"])
            self.assertEqual(search.call_args_list[1].kwargs["stages"], set())

    @patch("passage.ENABLED", True)
    @patch("rerank.URL", "")
    def test_passage_order_before_limit_respects_scope_and_manual_stages(self):
        self.add("one", ["Cache configuration.", "Cache expiry configuration."])
        self.add("two", ["Cache expiry private notes."], "private")
        with patch("passage.order", side_effect=lambda query, hits: hits[::-1]) as order:
            hit, = vectors.search("cache expiry", 1, collection="study", stages={"auto"})
            candidates = order.call_args.args[1]
            self.assertEqual(len(candidates), 2)
            self.assertEqual({h["documentId"] for h in candidates}, {"one"})
            self.assertEqual(hit, candidates[-1])
            vectors.search("cache expiry", 1, stages=set())
            with patch("rerank.URL", "local"), patch("rerank.order", side_effect=lambda q, h: h):
                vectors.search("cache expiry", 1, stages={"auto"})
            order.assert_called_once()

    @patch("passage.ENABLED", True)
    @patch("rerank.URL", "")
    def test_outline_request_without_matching_section_still_reranks(self):
        self.add("notes", ["Spring DI configuration.", "Spring dependency injection."])
        with patch("vectors.find_outline", return_value=None) as outline:
            hit, = vectors.search("Spring DI benefits", 1, diagnostics=True, stages={"auto"})
        outline.assert_called_once()
        self.assertEqual(hit["text"], "Spring dependency injection.")
        self.assertIn("passage", hit["scores"])
