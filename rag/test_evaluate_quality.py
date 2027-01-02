import unittest
from unittest.mock import patch

import evaluate_quality as quality
import vectors


def answer(text, *keys):
    return dict(status="answered", answer=text, sources=[
        dict(documentId=k, chunkIndex=0, filename=k+".txt", text=quality.FACTS[k][0]) for k in keys])


class EvaluationTests(unittest.TestCase):
    def test_two_facts_require_both_sources(self):
        expected = ["batch", "format"]
        result = answer("TSV files, up to 240 rows.", *expected)
        self.assertTrue(quality.grade(result, expected)["passed"])
        result["sources"].pop()
        self.assertEqual(quality.grade(result, expected)["supported"], ["batch"])
        result["answer"] = "240 rows"
        self.assertEqual(quality.grade(result, expected)["missing"], ["format"])

    def test_claim_links_must_match_fact(self):
        result = answer("TSV. 240 rows.", "format", "batch")
        result["verification"] = dict(claims=[dict(text="TSV.", citations=[2]),
                                              dict(text="240 rows.", citations=[1])])
        self.assertEqual(quality.grade(result, ["format", "batch"])["invalidCitations"], [1, 2])

    def test_source_integrity(self):
        for field, value in [("chunkIndex", 1), ("text", "invented"), ("filename", "another.txt"),
                             ("documentId", "other-cache")]:
            result = answer("37 minutes.", "cache")
            result["sources"][0][field] = value
            self.assertFalse(quality.grade(result, ["cache"])["passed"])

    def test_bad_or_negated_values_do_not_pass(self):
        for text in ("Cedar lasts 37 minutes", "Not 37 minutes", "137 minutes", "37 minutes on port 91"):
            self.assertFalse(quality.grade(answer(text, "cache"), ["cache"])["passed"])
        self.assertTrue(quality.grade(answer("37 minutes [1]", "cache"), ["cache"])["passed"])

    def test_abstention_requires_empty_answer_and_no_sources(self):
        result = dict(status="insufficient_evidence", answer=None, sources=[])
        self.assertTrue(quality.grade(result, [])["passed"])
        result.update(answer="Owned by the system")
        self.assertIn("answer-without-evidence", quality.grade(result, [])["flags"])

    def test_extra_grounded_detail_is_separate(self):
        row = quality.grade(answer("6 times with 19 seconds between retries.", "worker", "delay"), ["worker"])
        self.assertTrue(row["passed"])
        self.assertEqual(row["extraFacts"], ["delay"])
        self.assertEqual(row["supported"], ["worker"])

    @patch("evaluate_quality.sys.stderr")
    def test_fixture_isolation_and_aggregates(self, stderr):
        root = vectors.ROOT
        def build():
            self.assertNotEqual(root, vectors.ROOT)
        result = dict(status="insufficient_evidence", answer=None, sources=[])
        with patch("evaluate.build_fixtures", side_effect=build), patch("agent.answer", return_value=result), \
                patch("answers.answer", return_value=result):
            report = quality.report()
        self.assertEqual(vectors.ROOT, root)
        for mode in report["modes"].values():
            metrics = mode["metrics"]
            self.assertEqual(metrics["expectedFacts"], 12)
            self.assertEqual(metrics["correctAbstentions"], 4)
            self.assertEqual(metrics["falseAbstentions"], 10)
            self.assertIsNone(metrics["citationPrecision"])
