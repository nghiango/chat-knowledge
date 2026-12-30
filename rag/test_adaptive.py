import unittest
from unittest.mock import patch

import agent
import diagnostics


def hit(text):
    return dict(text=text, score=.8)


class AdaptiveTests(unittest.TestCase):
    def test_direct_answer_stops_with_budget_remaining(self):
        with patch("vectors.search", return_value=[hit("Stack is a data structure.")]):
            result = diagnostics.run(agent, "What is Stack?", 5, [], None, enabled=True)
        self.assertEqual(result["searches"], 1)
        self.assertEqual(result["diagnostics"]["plan"], dict(
            strategy="Definition", budget=2, automatic=True, stop="Cited answer accepted"))

    def test_one_pass_comparison_requires_both(self):
        with patch("vectors.search", return_value=[hit("Stack is a data structure.")]) as search:
            result = diagnostics.run(agent, "Stack vs Queue", 5, [], None, enabled=True, search_budget=1)
        self.assertEqual(search.call_count, 1)
        self.assertFalse(result["sources"])
        self.assertEqual(result["diagnostics"]["plan"]["stop"], "Search limit reached")

    def test_server_cap_overrides_requested_limit(self):
        with patch.object(agent, "MAX_SEARCHES", 1), patch("vectors.search", return_value=[]) as search:
            result = diagnostics.run(agent, "What is Stack? What is Queue?", 5, [], None,
                                     enabled=True, search_budget=6)
        self.assertEqual(search.call_count, 1)
        self.assertEqual(result["diagnostics"]["plan"]["budget"], 1)

    def test_fourth_pass_after_review(self):
        with patch("vectors.search", side_effect=[[hit(text)] for text in [
                "Kafka retries failed writes.", "Kafka producers send records.",
                "Retries can duplicate writes.", "Idempotence prevents duplicate writes."]]) as search, \
                patch("agent.decide", side_effect=[
                    dict(query="Kafka producer"),
                    dict(answer="", citations=[], next_query="duplicate writes"),
                    dict(answer="Retries can duplicate writes.", citations=[1]),
                    dict(supported=True, complete=False, query="idempotence"),
                    dict(answer="Idempotence prevents duplicate writes.", citations=[1]),
                    dict(supported=True, complete=True)]) as decide:
            result = diagnostics.run(agent, "How does Kafka handle retries?", 5, [], "Study", enabled=True)
        self.assertEqual(result["searches"], 4)
        self.assertEqual(result["sources"][0]["text"], result["answer"])
        self.assertEqual(result["diagnostics"]["attempts"][-1]["purpose"], "Review requested evidence")
        self.assertTrue(all(c.kwargs["collection"] == "Study" for c in search.call_args_list))

    def test_gap_query_keeps_entity(self):
        phrase = agent.gap_query("Redis cache expiry policy", [hit("Redis cache")], ["redis cache expiry policy"])
        self.assertEqual(phrase, "redis expiry policy")

    def test_missing_part_gets_spare_search(self):
        with patch("vectors.search", side_effect=[[], [hit("Stack is a data structure.")],
                [hit("JMM is the Java Memory Model.")]]) as search:
            result = agent.answer("What is JMM? What is Stack?", 5)
        self.assertEqual(search.call_args.args[0], "Java Memory Model")
        self.assertEqual(len(result["sources"]), 2)
