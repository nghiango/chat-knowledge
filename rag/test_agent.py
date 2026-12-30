import unittest
from unittest.mock import patch
import agent


def hit(text):
    return dict(text=text, score=.7)


@patch("agent.vectors.search")
@patch("agent.decide")
class AgentTests(unittest.TestCase):
    def test_planning_depth_and_context(self, decide, search):
        search.return_value = [dict(hit("The queue supports both operations."),
                                    section="Queue", relatedSections=["Read", "Write"])]
        for query, depth, expand in [("Queue features", 18, True),
                                     ("Why use both read and write?", 12, False)]:
            decide.side_effect = [dict(query=""), dict(answer="", citations=[], next_query="")]
            agent.answer(query, 5)
            self.assertEqual(search.call_args_list[0].args[1], depth)
            self.assertEqual(search.call_args_list[0].kwargs["expand"], expand)
            found = decide.call_args_list[0].args[1]["found"]
            if expand:
                self.assertEqual(found[0]["nearby"], ["Read", "Write"])
            else:
                self.assertEqual(found, ["Queue"])
            search.reset_mock()
            decide.reset_mock()

    def test_unverified_rewrite_preserves_reviewed_answer(self, decide, search):
        search.return_value = [hit("Membership is free.")]
        decide.side_effect = [dict(query="membership"), dict(answer="Membership is free.", citations=[1]),
                              dict(supported=True, complete=True, readable=False),
                              dict(answer="Membership costs 99 dollars.", citations=[1])]
        result = agent.answer("How much is membership?", 5)
        self.assertEqual(result["answer"], "Membership is free.")
        self.assertEqual(decide.call_count, 4)

    def test_reviewer_requests_more_evidence(self, decide, search):
        search.side_effect = [[hit("The library opens at 9 am.")],
                              [hit("The library closes at 6 pm.")],
                              [hit("Saturday closing time is 4 pm.")]]
        decide.side_effect = [
            {"query": "closing hours"},
            {"answer": "Closing time is 6 pm.", "citations": [2]},
            {"supported": False, "complete": False, "query": "Saturday schedule"},
            {"answer": "Saturday closing time is 4 pm.", "citations": [1, 2, 3]},
            {"supported": True, "complete": True}]
        events = []
        result = agent.answer("When is Saturday closing time?", 5, collection="study", publish=events.append)
        self.assertEqual(result["searches"], 3)
        self.assertEqual(result["status"], "answered")
        self.assertEqual([c.kwargs["collection"] for c in search.call_args_list], ["study"]*3)
        self.assertEqual([e["stage"] for e in events].count("review"), 2)

    def test_no_out_of_scope_fallback(self, decide, search):
        search.return_value = []
        result = agent.answer("How long?", 5, collection="empty")
        self.assertEqual(result["status"], "insufficient_evidence")
        decide.assert_not_called()

    def test_repeated_results_stop(self, decide, search):
        search.return_value = [hit("A library card is required.")]
        decide.side_effect = [dict(query=""), dict(answer="", citations=[], next_query="schedule")]
        self.assertFalse(agent.answer("When does the library open?", 5)["sources"])
        self.assertEqual(search.call_count, 2)

    def test_no_unreviewed_results(self, decide, search):
        search.return_value = [hit("A library card is required.")]
        decide.side_effect = [dict(query=""), dict(answer="Membership is free.", citations=[1]),
                              dict(supported=False, complete=False, query="")]
        self.assertIsNone(agent.answer("How much is membership?", 5)["answer"])

    def test_citation_bounds_and_numbers(self, decide, search):
        pool = [hit("The fee is 30 dollars.")]
        cards = agent.evidence_cards("fee", pool)
        for ids in ([0], [2], [True], [], [1]):
            self.assertIsNone(agent.resolve(dict(answer="The fee is 9 dollars.", citations=ids),
                                            cards, pool)[0])

    def test_direct_definition_needs_no_generation(self, decide, search):
        search.return_value = [hit("PECS is a guideline for choosing wildcard bounds.")]
        self.assertEqual(agent.answer("What is PECS?", 5)["status"], "answered")
        decide.assert_not_called()

    def test_comparison_retrieves_both_sides_in_scope(self, decide, search):
        search.side_effect = [[hit("Both are data structures.")],
                              [hit("Stack is a last-in first-out data structure.")],
                              [hit("Queue is a first-in first-out data structure.")]]
        result = agent.answer("Compare Stack and Queue", 5, collection="CS")
        self.assertEqual(result["searches"], 3)
        self.assertEqual(len(result["sources"]), 2)
        self.assertIn("- **Stack**", result["answer"])
        self.assertIn("- **Queue**", result["answer"])
        self.assertTrue(all(c.kwargs["collection"] == "CS" for c in search.call_args_list))
        decide.assert_not_called()

    def test_cancellation_stops_before_planning(self, decide, search):
        search.return_value = [hit("A book is on a shelf.")]
        def publish(event):
            if event["stage"] == "plan":
                raise BrokenPipeError()
        with self.assertRaises(BrokenPipeError):
            agent.answer("Where can I find a book?", 5, publish=publish)
        decide.assert_not_called()
