import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import evaluate_study as study
import sections
import semantic_review
import study_cases
import study_report as report


def case():
    return next(study_cases.cases())


def sample():
    return dict(id="Jav-01", topic="Java", kind="definition", split="development",
                layout="together", status="answered", ms=400, retrieved=1, eligible=1,
                cited=1, valid=1, documents=1, citations=1, events=[], passed=True,
                outcome="pass", complete=True, facts=[True, True], supported=1,
                claims=1, contradicted=0)


def run(*rows):
    return dict(cases=list(rows), schema=1, bank="frozen", corpus="A", model="small",
                embedding="local", judge="large", split="all", timestamp="now", documents=5)


class StudyTests(unittest.TestCase):
    def test_frozen_bank(self):
        bank = list(study_cases.cases())
        self.assertEqual(len(bank), 108)
        for key in ("id", "question"):
            self.assertEqual(len({r[key] for r in bank}), len(bank))
        self.assertFalse(set(semantic_review.RUBRICS).intersection(c["question"] for c in bank))
        for split, size in [("development", 84), ("holdout", 24)]:
            rows = [c for c in bank if c["split"] == split]
            self.assertEqual(len(rows), size)
            self.assertEqual({c["kind"] for c in rows}, set(study_cases.KINDS.values()))

    def test_inventory(self):
        for values, expected in [(["JMM"], "absent"), (["JMM ", "happens-before"], "split"),
                                 (["JMM happens-before"], "together")]:
            doc = sections.Document([dict(text=text) for text in values])
            self.assertEqual(study.inventory(case(), {"1": doc.text.lower()}, {"1": ("a.md",doc)}), expected)

    def test_multi_document_recall_and_gate(self):
        c = dict(case(), kind="multi-document")
        hit = dict(documentId="1", text="JMM happens-before")
        self.assertEqual(study.recall(c, [hit]), .5)
        self.assertEqual(study.recall(c, [hit, dict(hit, documentId="2")]), 1)
        row = sample()
        with patch("semantic_review.review", return_value=dict(passed=True, complete=True,
                                                              claims=[], outcome="pass")):
            study.grade(c, row, {}, [])
        self.assertFalse(row["passed"])
        self.assertEqual(report.diagnosis(row), "ranking")
        self.assertNotIn(c["question"], semantic_review.RUBRICS)

    def test_evaluation_does_not_send_rubric_to_model_or_export_content(self):
        def answer(q, limit, trace):
            self.assertEqual(q, case()["question"])
            self.assertNotIn(q, semantic_review.RUBRICS)
            self.assertFalse(hasattr(trace, "markers"))
            trace.record(q, [dict(text="JMM happens-before secret")], [])
            return dict(status="insufficient_evidence", answer="", sources=[])
        with patch("planned.answer", side_effect=answer):
            row, _ = study.generate(case(), {})
        self.assertEqual((row["retrieved"], row["eligible"]), (1, 0))
        self.assertNotIn("secret", json.dumps(row))

    def test_timeouts_do_not_pass(self):
        with patch("planned.answer", side_effect=TimeoutError) as model:
            row, payload = study.generate(case(), {})
        self.assertEqual(model.call_count, 2)
        self.assertIsNone(payload)
        self.assertEqual(report.diagnosis(row), "error")

    def test_loss_stage(self):
        row = dict(sample(), passed=False, outcome="retrieval gap", retrieved=.5, eligible=.5)
        self.assertEqual(report.diagnosis(row), "retrieval")
        self.assertEqual(report.diagnosis(dict(row, layout="split")), "chunking")
        self.assertEqual(report.diagnosis(dict(row, eligible=0)), "ranking")
        self.assertEqual(report.diagnosis(dict(row, outcome="generation gap")), "generation")
        self.assertEqual(report.diagnosis(dict(row, outcome="claim support")), "verification")
        self.assertEqual(report.diagnosis(dict(row, passed=None)), "ungraded")

    def test_metrics_denominators(self):
        rows = [sample(), dict(sample(), passed=None, complete=None, facts=None),
                dict(status="error", ms=900), dict(status="skipped")]
        m = report.metrics(rows)
        self.assertEqual((m["n"],m["passed"],m["measured"],m["facts"]), (3,1,2,2))
        self.assertEqual(m["p95"], 900)
        self.assertEqual(report.metrics([])["n"], 0)

    def test_compatible_regression_only(self):
        prior = run(sample())
        now = run(dict(sample(), passed=False, outcome="generation gap"))
        self.assertIn("Lost — Jav-01", report.render(now, prior))
        self.assertIn("Gained — Jav-01", report.render(prior, now))
        self.assertIn("Newly ungraded", report.render(run(dict(sample(), passed=None)), prior))
        for field in ("corpus","model","judge","embedding","bank","split","schema"):
            self.assertIn("withheld", report.render(dict(now, **{field:"changed"}), prior))

    def test_publish_keeps_previous_on_empty_or_broken_run(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"study.json"
            raw = Path(tmp)/"study.tmp"
            raw.write_text(json.dumps(run(sample())))
            report.publish(raw, path)
            original = path.read_bytes()
            for bad in ("{", json.dumps(run())):
                raw.write_text(bad)
                with self.assertRaises(ValueError):
                    report.publish(raw, path)
                self.assertEqual(original, path.read_bytes())
            raw.write_text(json.dumps(run(dict(sample(), passed=False, outcome="generation gap"))))
            report.publish(raw, path)
            self.assertEqual(path.with_suffix(".previous.json").read_bytes(), original)
            self.assertIn("Lost — Jav-01", path.with_suffix(".md").read_text())

    def test_review_and_report_with_frozen_bank(self):
        import hashlib
        bank = list(study_cases.cases())
        row = sample()
        answer = dict(status="answered", answer="Private text.", sources=[dict(text="Private text.")])
        with patch("agent.decide", side_effect=[dict(claim1="supported"),
                                                dict(first=True, second=False),
                                                dict(first=True, second=True)]):
            study.grade(bank[0], row, answer, [])
        self.assertEqual(report.diagnosis(row), "generation")
        hidden = dict(row, id=bank[-1]["id"], split="holdout")
        data = run(row, hidden)
        data["bank"] = hashlib.sha256(json.dumps(bank, sort_keys=True).encode()).hexdigest()
        text = report.render(data)
        self.assertIn(bank[0]["question"], text)
        self.assertIn(bank[0]["facts"][1], text)
        self.assertNotIn(bank[-1]["question"], text)
        self.assertNotIn("Private text", text)


class ComparisonTests(unittest.TestCase):
    def test_only_matching_runs(self):
        from compare_study import compare
        left = dict(run(sample()), version="1.30.0")
        right = dict(left, model="large")
        for key in ("version", "corpus", "bank", "judge", "embedding", "split"):
            with self.assertRaises(ValueError):
                compare(left, dict(right, **{key: "changed"}))
        with self.assertRaises(ValueError):
            compare(left, left)
        with self.assertRaises(ValueError):
            compare(left, dict(right, cases=[dict(sample(), status="skipped")]))

    def test_paired_grades_and_plan_reporting(self):
        from compare_study import compare
        planned = dict(sample(), events=["fact_search", "fact_search", "plan_verified"])
        left = dict(run(planned, dict(sample(), id="b", passed=None)), version="1.30.0")
        right = dict(left, model="large", cases=[dict(planned, passed=False), dict(sample(), id="b")])
        report = compare(left, right)
        self.assertIn("small only · 1", report)
        self.assertIn("large only · 0", report)
        self.assertIn("Plan accepted | large | 0/1", report)
        self.assertIn("Both facts searched | small | 1/1", report)
