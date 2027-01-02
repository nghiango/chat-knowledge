import unittest
from unittest.mock import Mock, patch

import agent
import claims
import diagnostics


def hit(text, doc="a"):
    return dict(text=text, documentId=doc, filename=doc+".md", score=.8)


class QualityTests(unittest.TestCase):
    def test_batch_verdicts_are_independent_and_fail_closed(self):
        cards = [hit("Membership is free."), hit("Books circulate.", "b")]
        batch = Mock(return_value=dict(claim2=dict(supported=True, citations=[2]),
                                       claim1=dict(supported=False, citations=[1]),
                                       claim3=dict(supported=True, citations=[True])))
        result = claims.check(dict(answer="First claim. Second claim. Third claim. Fourth claim.",
                                   sources=cards), cards, None, batch=batch)
        batch.assert_called_once()
        self.assertEqual(result["answer"], "Second claim.")
        self.assertEqual(result["sources"], cards[1:])
        self.assertEqual(result["verification"]["removed"], 3)

    def test_two_batches_maximum(self):
        cards = [hit("Source text.")]
        batch = Mock(return_value={})
        self.assertIsNone(claims.check(dict(answer="Sentence. " * 12, sources=cards), cards, None, batch=batch))
        self.assertEqual(batch.call_count, 2)

    def test_conflicts_require_matching_statements_and_different_documents(self):
        a = hit("Loans last 14 days. Redis is enabled.")
        b = hit("Loans last 30 days. Redis is not enabled.", "b")
        pairs = claims.conflicts(a["text"], [a], [a, b])
        self.assertEqual(len(pairs), 2)
        self.assertEqual(pairs[0][1]["filename"], "b.md")
        for other in [hit(b["text"]), hit("Student loans last 30 days.", "b"),
                      hit("Loans last 14 days.", "b"), hit("Loans last 30 weeks.", "b")]:
            self.assertFalse(claims.conflicts(a["text"], [a], [other]))
        self.assertFalse(claims.conflicts("Other answer", [a], [b]))

    def test_disputed_answer_skips_memory(self):
        with patch("vectors.search", return_value=[hit("Quota is a limit of 10 requests."),
                                                   hit("Quota is a limit of 20 requests.", "b")]):
            result = diagnostics.run(agent, "What is quota?", 5, [], "Study", enabled=True)
        self.assertTrue(result["verification"]["partial"])
        self.assertEqual(len(result["verification"]["conflicts"]), 1)
        self.assertNotIn("memory", result)
        self.assertIn("search", result["diagnostics"]["timing"]["stages"])

    def test_recovery_within_budget_or_keep_supported_subset(self):
        loans = hit("Loans last 14 days.")
        fees = hit("Fees cost 2 dollars.", "b")
        for extra in [loans, fees]:
            with patch("vectors.search", side_effect=[[loans], [extra]]) as search, \
                    patch("agent.decide", side_effect=[
                        dict(query=""), dict(answer="Loans last 14 days. Fees cost 99 dollars.", citations=[1]),
                        dict(supported=True, complete=False, query="fees"),
                        dict(answer="Loans last 14 days. Fees cost 2 dollars.", citations=[1, 2]),
                        dict(supported=True, complete=True)]):
                result = diagnostics.run(agent, "How long are loans?", 5, [], "Books", enabled=True, search_budget=2)
            self.assertEqual(result["searches"], 2)
            self.assertEqual(search.call_args.kwargs["collection"], "Books")
            self.assertEqual(result["verification"]["partial"], extra == loans)
            self.assertIn("14 days", result["answer"])
            self.assertNotIn("99", result["answer"])
            self.assertTrue(result["diagnostics"]["plan"]["recoveryAttempted"])

    def test_definition_recovery_retains_valid_claim_on_empty_search(self):
        source = hit("A queue stores items.")
        with patch("vectors.search", side_effect=[[source], []]), \
                patch("answers.generate", return_value=dict(supported=True, quotes=[source["text"]],
                      answer="A queue stores items. It always sorts them.")), \
                patch("agent.decide", side_effect=[dict(supported=False, citations=[]), dict(query="queue sorting")]):
            result = agent.answer("What is queue?", 5)
        self.assertEqual(result["answer"], source["text"])
        self.assertEqual(result["searches"], 2)
        self.assertTrue(result["verification"]["partial"])

    def test_paired_roles_preserve_wrapped_qualifications(self):
        query = "Why do we need both API and CLI?"
        api = "- **API (Application Programming Interface):** Used by other programs.\n  Access is limited."
        cli = "- **CLI (Command Line Interface):** Used from the terminal."
        self.assertIsNone(agent.paired_entries(query, [hit(api), hit(cli)]))
        result = agent.paired_entries(query, [hit(cli+"\n"+api)])
        self.assertIn("Access is limited.", result["answer"])
        self.assertTrue(result["answer"].startswith("- **API"))

    def test_no_recovery_for_complete_review(self):
        with patch("vectors.search", return_value=[hit("Loans last 14 days.")]) as search, \
                patch("agent.decide", side_effect=[dict(query=""),
                    dict(answer="Loans last 14 days. Fees cost 99 dollars.", citations=[1]),
                    dict(supported=True, complete=True, query="fees")]):
            result = agent.answer("How long are loans?", 5)
        self.assertEqual(result["answer"], "Loans last 14 days.")
        self.assertEqual(search.call_count, 1)

    def test_agent_records_one_call_for_three_paraphrases(self):
        source = hit("Books circulate. Library members pay nothing.")
        supported = dict(supported=True, citations=[1])
        with patch("vectors.search", return_value=[source]), \
                patch("agent.decide", side_effect=[
                    dict(answer="Books are lent. Membership is free. Snacks are free.", citations=[1]),
                    dict(claim1=supported, claim2=supported, claim3=dict(supported=False, citations=[])),
                    dict(supported=True, complete=True)]) as decide:
            result = diagnostics.run(agent, "Describe library membership", 5, [], None,
                                     enabled=True, search_budget=1)
        self.assertEqual(len(decide.call_args_list[1].args[1]["claims"]), 3)
        self.assertEqual(result["diagnostics"]["timing"]["claimCalls"], 1)
        self.assertNotIn("Snacks", result["answer"])
        self.assertEqual(result["verification"]["removed"], 1)

    def test_all_rejected_rechecks_one_grounded_unit_only(self):
        source = hit("The library offers free membership.")
        rejected = dict(supported=False, citations=[])
        batch = Mock(return_value=dict(claim1=rejected, claim2=rejected))
        judge = Mock(return_value=dict(supported=True, citations=[1]))
        result = claims.check(dict(answer="Membership is free. Moon rocks are available.",
                                   sources=[source]), [source], judge, batch=batch)
        judge.assert_called_once_with("Membership is free.", [source])
        self.assertEqual(result["answer"], "Membership is free.")
        self.assertTrue(result["verification"]["partial"])
        judge.return_value = rejected
        self.assertIsNone(claims.check(dict(answer="Membership is free. Moon rocks are available.",
                                        sources=[source]), [source], judge, batch=batch))
