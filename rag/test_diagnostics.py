import unittest
from unittest.mock import patch

import agent
import answers
import diagnostics
from evaluate_report import grade, retrieval_metrics


def hit(text, score=.6, key="book"):
    return dict(documentId=key, section="Queues", text=text, score=score)


class DiagnosticTests(unittest.TestCase):
    def test_levels_and_missing_parts(self):
        self.assertEqual(diagnostics.assess("queues", [])["level"], "low")
        self.assertEqual(diagnostics.assess("queues", [hit("Queue operations", .35)])["level"], "medium")
        signals = diagnostics.assess("queues", [hit("Queues store items."), hit("Queues allow reads.", key="two")])
        self.assertEqual(signals["level"], "high")
        self.assertEqual(signals["headingTerms"], ["queues"])
        self.assertEqual(signals["repeatedTerms"], ["queues"])
        result = diagnostics.assess("Redis vs Kafka", [hit("Redis is a key-value store.")])
        self.assertEqual(result["missingParts"], ["Kafka"])
        self.assertEqual(result["level"], "low")

    def test_trace_opt_in_and_no_history_echo(self):
        with patch("vectors.search", return_value=[hit("Low", .1)]):
            self.assertNotIn("diagnostics", diagnostics.run(answers, "Why?", 5, None, None))
            result = diagnostics.run(answers, "Why?", 5, [dict(query="secret", answer="private")],
                                     None, enabled=True)
            trace = result["diagnostics"]
            self.assertEqual(trace["outcome"], "no_eligible_passage")
            self.assertEqual(trace["attempts"][0]["query"], "Why?")
            self.assertNotIn("private", str(trace))

    def test_final_confidence_uses_citations(self):
        trace = diagnostics.Trace("redis kafka")
        trace.record("query", [1, 2], [hit("redis"), hit("kafka")])
        result = trace.result(dict(status="answered", sources=[hit("redis")]))
        self.assertEqual(result["diagnostics"]["coverage"], .5)
        self.assertEqual(result["diagnostics"]["attempts"][0]["coverage"], 1.)

    def test_attempts_and_rewrites(self):
        with patch("vectors.search", side_effect=[[hit("Stack is a last-in first-out structure.")],
                                                   [hit("Queue is a first-in first-out structure.")]]):
            result = diagnostics.run(agent, "Stack vs Queue", 5, None, None, enabled=True)
        trace = result["diagnostics"]
        self.assertEqual([a["query"] for a in trace["attempts"]],
                         ["Stack vs Queue", "What is Queue?"])
        self.assertEqual(trace["outcome"], "cited_answer")
        self.assertEqual(result["searches"], 2)
        self.assertEqual(result["status"], "answered")
        self.assertEqual(trace["plan"]["strategy"], "Comparison")

    def test_report_missing_targets_and_bad_citation(self):
        self.assertEqual(retrieval_metrics([1, 2, 8, None]),
                         dict(top1=.25, recall5=.5, recall10=.75, mrr=.40625))
        result = dict(status="answered", answer="14 days", sources=[hit("Wrong source")])
        checks = grade(result, ["14 days"], hit("14 days"))
        self.assertTrue(checks["expectedFact"])
        self.assertFalse(checks["citedFact"])
        self.assertFalse(grade(result, [], hit("14 days"))["abstained"])
