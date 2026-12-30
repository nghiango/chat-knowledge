import unittest
from unittest.mock import Mock, patch

import agent
import claims


def hit(text):
    return dict(text=text, score=.9)


class ClaimTests(unittest.TestCase):
    def test_independent_review_drops_unsupported_and_remaps_sources(self):
        cards = [hit("Traffic uses TLS."), hit("Redis stores data in memory.")]
        judge = Mock(side_effect=[dict(supported=True, citations=[2]), dict(supported=False, citations=[])])
        checked = claims.check(dict(answer="Redis is an in-memory store. It guarantees durability.",
                                    sources=cards), cards, judge)
        self.assertEqual(checked["answer"], "Redis is an in-memory store.")
        self.assertEqual(checked["sources"], cards[1:])
        self.assertEqual(checked["verification"]["claims"][0]["citations"], [1])
        self.assertTrue(checked["verification"]["partial"])
        self.assertNotIn("durability", str(checked))
        self.assertEqual(judge.call_count, 2)

    def test_malformed_decisions_and_cross_source_numbers(self):
        cards = [hit("Loans last 14 days."), hit("The library has 30 rooms.")]
        for ids in [[], [3], [True], [0], [1], None]:
            result = claims.check(dict(answer="Loans run for 30 days.", sources=cards), cards,
                                  lambda *_: dict(supported=True, citations=ids))
            self.assertIsNone(result)

    def test_partial_after_review(self):
        with patch("vectors.search", return_value=[hit("Loans last 14 days.")]), \
                patch("agent.decide", side_effect=[
                    dict(answer="Loans last 14 days. They cost 50 dollars.", citations=[1]),
                    dict(supported=True, complete=False)]) as decide:
            result = agent.answer("How long are loans and their fees?", 5, search_budget=1)
        self.assertEqual(result["answer"], "Loans last 14 days.")
        self.assertEqual(result["verification"]["removed"], 1)
        self.assertNotIn("50", decide.call_args.args[1]["answer"])

    def test_structures_preserved(self):
        for block in ["```java\na();\nb();\n```", "```mermaid\ngraph LR\nA --> B\n```",
                      "| A | B |\n|---|---|\n| X | Y |"]:
            self.assertEqual(claims.units(block), [block])

    def test_missing_independent_part(self):
        with patch("vectors.search", side_effect=[[hit("Stack is a data structure.")], []]):
            result = agent.answer("What is Stack? What is Queue?", 5)
        self.assertEqual(result["verification"]["missing"], ["What is Queue"])
        self.assertEqual(result["verification"]["claims"][0]["citations"], [1])

    def test_comparison_maps_separate_passages(self):
        with patch("vectors.search", return_value=[hit("Stack is a data structure."),
                                                   hit("Queue is a data structure.")]):
            result = agent.answer("Stack vs Queue", 5)
        self.assertEqual([c["citations"] for c in result["verification"]["claims"]], [[1], [2]])

    def test_emphasized_summary_requires_exact_topic_heading_and_known_alias(self):
        row = dict(hit("    - **GC reclaims objects unreachable from GC roots.**"),
                   section="JVM › How does garbage collection actually work?")
        self.assertEqual(agent.heading_summary("What is garbage collection?", [row])["answer"],
                         "GC reclaims objects unreachable from GC roots.")
        self.assertIsNone(agent.heading_summary("What is garbage collection?", [dict(row, section="GC pauses")]))
        self.assertIsNone(agent.heading_summary("What is garbage collection?", [dict(row, text="- **X reclaims unreachable objects.**")]))

    def test_no_matching_qualified_prefix(self):
        self.assertIsNone(claims.exact_index("Redis persists data", [hit("Redis persists data only if configured.")]))
