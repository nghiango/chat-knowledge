import unittest
from unittest.mock import patch

import agent
import answers
import claims
import grounding


def hit(text):
    return dict(text=text, score=.8)


class GroundingTests(unittest.TestCase):
    def test_cannot_join_subject_and_value_from_separate_sentences(self):
        question = "How long does Orchid keep audit logs?"
        for text in ("Lilac keeps audit logs for 58 days.",
                     "Orchid is available. Lilac keeps audit logs for 58 days.",
                     "Orchid keeps backups for 58 days. Orchid keeps audit logs for 20 days."):
            self.assertFalse(grounding.support(question, "58 days", [hit(text)]))
        good = hit("Orchid stores audit logs for 58 days.")
        self.assertEqual(grounding.support(question.lower(), "58 days", [good]), [good])

    def test_dimensions_and_aliases(self):
        source = hit("Delta timeout is 15 seconds.")
        for value in ("15 minutes", "15 ms", "15 percent", "15 rows", "15 hours"):
            self.assertFalse(grounding.support("What is the Delta timeout?", value, [source]))
        self.assertTrue(grounding.support("What is the Delta timeout?", "15 sec", [source]))

    def test_port_needs_port_evidence(self):
        for answer in ("92", "It uses port 92."):
            query = "What port does Prism use?"
            self.assertFalse(grounding.support(query, answer, [hit("Prism waits 92 seconds.")]))
            self.assertTrue(grounding.support(query, answer, [hit("Prism listens on port 92.")]))

    def test_owner_must_be_supported(self):
        question = "Who owns the Prism service?"
        source = hit("Prism is owned by Mercury.")
        self.assertFalse(grounding.support(question, "Venus", [source]))
        self.assertTrue(grounding.support(question, "Mercury", [source]))

    def test_remap_claims_after_pruning_and_preserve_partial(self):
        size = hit("Opal accepts batches of 56 rows.")
        fmt = hit("Opal accepts XML files.")
        raw = claims.mapped(dict(status="answered", answer="56 rows"), [
            ("Opal accepts batches of 56 rows.", [fmt, size], "review")], 1, ["other"])
        result = grounding.validate("How many rows per Opal batch?", raw)
        self.assertEqual(result["sources"], [size])
        self.assertEqual(result["verification"]["claims"][0]["citations"], [1])
        self.assertTrue(result["verification"]["partial"])
        self.assertEqual(result["verification"]["missing"], ["other"])

    def test_two_dimensions_need_two_supporting_citations(self):
        a = hit("Delta retries failed messages 4 times.")
        b = hit("Delta waits 9 seconds between retries.")
        q = "How many times does Delta retry and how long does it wait?"
        self.assertEqual(grounding.support(q, "4 times with a 9 second pause.", [a, b]), [a, b])
        self.assertFalse(grounding.support(q, "4 times with a 9 second pause.", [a]))

    @patch("vectors.search", return_value=[hit("Prism logs are retained for 55 days.")])
    def test_classic_real_quote_wrong_entity(self, search):
        with patch("answers.generate", return_value=dict(supported=True, answer="55 days",
                   quotes=["Prism logs are retained for 55 days."])):
            self.assertIsNone(answers.answer("How long does Quartz keep logs?", 5)["answer"])

    @patch("vectors.search", return_value=[hit("Prism has a queue.")])
    def test_agent_positive_review_cannot_override_missing_owner(self, search):
        with patch("agent.decide", side_effect=[
                dict(answer="Prism is owned by Venus.", citations=[1]),
                dict(supported=True, complete=True)]):
            result = agent.answer("Who owns Prism?", 5, search_budget=1)
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertFalse(result["sources"])
