import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import evaluate_advanced
import evaluate_markdown as bench
import vectors


class MarkdownEvaluationTests(unittest.TestCase):
    docs = {"a": ("notes.md", bench.sections.Document([dict(text="Intro\n"), dict(text="Cache expires.")]))}
    hit = dict(documentId="a", filename="notes.md", chunkIndex=1, text="Cache expires.")

    def test_benchmark_is_distinct(self):
        questions = [q for cases in bench.CASES.values() for q, *_ in cases]
        questions += [q for q, _ in bench.UNKNOWN.values()]
        self.assertEqual(len(set(questions)), 24)
        self.assertFalse(set(questions).intersection(evaluate_advanced.CASES))

    def test_snapshot_isolated_and_current(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(vectors, "ROOT", Path(tmp)), \
                patch.object(vectors, "embed", return_value=[bytes(4*vectors.DIM)]):
            root = Path(tmp)
            data = json.dumps([dict(text="Test", index=0, page=None)]).encode()
            for key in ["current", "stale", "plain", "missing"]:
                path = root/key
                path.mkdir()
                if key != "missing":
                    (path/"content").write_text("private original")
                (path/"name").write_text("input.txt" if key == "plain" else "input.MD")
                (path/"chunks.json").write_bytes(data if key != "stale" else b"[]")
                vectors.index(key, data)
            before = (root/vectors.DATABASE).read_bytes()
            with bench.snapshot() as docs:
                self.assertEqual(list(docs), ["current"])
                self.assertNotEqual(root, vectors.ROOT)
                self.assertEqual((vectors.ROOT/"current/content").read_bytes(), b"")
                self.assertFalse((vectors.ROOT/"plain").exists())
            self.assertEqual(root, vectors.ROOT)
            self.assertEqual(before, (root/vectors.DATABASE).read_bytes())

    def test_source_bounds_and_text(self):
        self.assertTrue(bench.valid(dict(self.hit, contextStart=0, text="Intro\nCache expires."), self.docs))
        for change in [dict(chunkIndex=0), dict(chunkIndex=True), dict(contextEnd=2),
                       dict(filename="other.md"), dict(text="invented"), dict(documentId="other")]:
            self.assertFalse(bench.valid(dict(self.hit, **change), self.docs))

    def test_legacy_overlapping_children_are_not_double_counted(self):
        overlap = "x" * 150
        doc = bench.sections.Document([dict(text="alpha " + overlap), dict(text=overlap + " omega")])
        hit = dict(self.hit, contextStart=0, text="alpha " + overlap + " omega")
        self.assertTrue(bench.valid(hit, {"a": ("notes.md", doc)}))

    def test_coverage_requires_answer_and_source(self):
        result = dict(status="answered", answer="Cache expires.", sources=[self.hit])
        self.assertTrue(bench.grade(result, ["cache", "expir"], self.docs)["passed"])
        result.update(answer="Cache updated.")
        checks = bench.grade(result, ["cache", "expir", "updated"], self.docs)
        self.assertEqual(checks["missing"], [1])
        self.assertEqual(checks["uncited"], [2])
        self.assertFalse(checks["passed"])

    def test_unanswerable_requires_clean_abstention(self):
        result = dict(status="insufficient_evidence", answer=None, sources=[])
        self.assertTrue(bench.grade(result, [], self.docs)["passed"])
        result["sources"] = [self.hit]
        self.assertFalse(bench.grade(result, [], self.docs)["passed"])

    def test_skips_are_not_misses(self):
        row = dict(passed=False, status="insufficient_evidence", invalidCitations=[])
        summary = bench.summarize([dict(markers=["a"], skipped=True),
                                   dict(markers=["b"], rank=None, classic=row, agentic=row)])
        self.assertEqual(summary["answerable"], 1)
        self.assertEqual(summary["skipped"], 1)
        self.assertEqual(summary["agentic"]["falseAbstentions"], 1)

    def test_retry_only_once_on_timeout(self):
        with patch("answers.answer", side_effect=[bench.URLError(TimeoutError()),
                dict(status="insufficient_evidence", answer=None, sources=[])]):
            self.assertTrue(bench.run_mode(bench.answers, "test", [], {})["retried"])
        with patch("answers.answer", side_effect=TimeoutError()) as answer:
            with self.assertRaises(TimeoutError):
                bench.run_mode(bench.answers, "test", [], {})
            self.assertEqual(answer.call_count, 2)
