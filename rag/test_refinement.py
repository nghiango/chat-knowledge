import unittest
from time import monotonic
from unittest.mock import patch

import diagnostics
import refinement


class RefinementTests(unittest.TestCase):
    question = "How does Cedar ledger handle retries?"
    first = "Cedar writes a ledger entry together with the order."
    second = "A background worker reads the ledger and publishes the order."

    def setUp(self):
        self.trace = diagnostics.Trace(self.question)
        self.trace.pool = [
            dict(documentId=str(i), filename="guide.md", score=.8, section="Cedar", text=text)
            for i, text in enumerate([self.first, self.second])]
        self.draft = dict(status="answered", answer=self.first, sources=self.trace.pool[:1])
        self.events = []
        check = patch("agent.decide", return_value=dict(supported=True, complete=True))
        self.review = check.start()
        self.addCleanup(check.stop)

    def run_check(self, seconds=60):
        return refinement.refine(self.question, self.draft, self.trace, monotonic()+seconds, self.events.append)

    def test_two_documents(self):
        result = self.run_check()
        self.assertEqual(result["answer"], self.first+"\n\n"+self.second)
        self.assertEqual([r["citations"] for r in result["verification"]["claims"]], [[1], [2]])
        self.assertEqual(self.events, [dict(type="routing", route="refined")])

    def test_one_excerpt(self):
        self.trace.pool.pop()
        self.trace.pool[0]["text"] += "\n\n"+self.second+"\n\nAnother unrelated detail."
        result = self.run_check()
        self.assertEqual(len(result["sources"]), 1)
        self.assertNotIn("unrelated", result["answer"])
        self.assertEqual([r["citations"] for r in result["verification"]["claims"]], [[1], [1]])

    def test_unrelated_or_code(self):
        self.trace.pool[1]["section"] = "Another topic"
        self.assertIsNone(self.run_check())
        self.trace.pool[1].update(section="Cedar", text="```text\n"+self.second+"\n```")
        self.assertIsNone(self.run_check())
        self.review.assert_not_called()

    def test_condition(self):
        self.question = "What does PUT AB do when the item already exists?"
        self.trace.pool[0]["text"] = "`AB`: Ensures the item is created only if it does not already exist."
        result = self.run_check()
        self.assertIn("existing item remains unchanged", result["answer"])
        self.assertEqual(result["verification"]["claims"][0]["citations"], [1])
        for query in [self.question.replace("AB", "CD"), self.question.replace("item", "row")]:
            self.assertFalse(list(refinement.conditional(query, self.trace.pool)))

    def test_review_required(self):
        for verdict in [{}, dict(supported=True, complete=False), dict(supported=1, complete=True)]:
            self.review.return_value = verdict
            self.assertIsNone(self.run_check())
        self.review.side_effect = TimeoutError
        self.assertIsNone(self.run_check())
        self.assertEqual(self.draft["answer"], self.first)

    def test_keep_original(self):
        with patch("claims.conflicts", return_value=True):
            self.assertIsNone(self.run_check())
        self.assertIsNone(self.run_check(1))
        self.draft["answer"] += "\n\n"+self.second
        self.assertIsNone(self.run_check())
        self.draft.update(answer=self.first, verification=dict(partial=True))
        self.assertIsNone(self.run_check())
        self.review.assert_not_called()

    def test_adaptive_stream_only_announces_routes(self):
        import adaptive

        def initial(query, limit, history, collection, trace):
            trace.record(query, self.trace.pool, self.trace.pool)
            return self.draft

        with patch("answers.answer", side_effect=initial), patch("completeness.review", return_value=None):
            result = diagnostics.run(adaptive, self.question, 5, None, None, self.events.append, enabled=True)
        self.assertEqual(result["diagnostics"]["routing"], dict(route="refined", reason="complementary"))
        self.assertEqual([event["route"] for event in self.events], ["classic", "refined"])
        self.assertTrue(all("answer" not in event for event in self.events))
