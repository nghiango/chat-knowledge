import unittest
from unittest.mock import patch

import agent
import answers
import understanding


class UnderstandingTests(unittest.TestCase):
    def test_position_uses_fresh_scoped_evidence(self):
        history = [dict(query="Redis use cases", answer="1. Cache\n2. Sessions\n3. Rate limiting")]
        source = dict(text="### 3. Rate limiting\n- **Definition:** Bound the request rate.",
                      section="Redis › 3. Rate limiting", score=.8)
        for engine in (answers, agent):
            with patch("vectors.search", return_value=[source]) as search:
                result = engine.answer("Explain the third one", 5, history, collection="redis")
                self.assertEqual(search.call_args.args[0], "Redis Rate limiting")
                self.assertEqual(search.call_args.kwargs["collection"], "redis")
                self.assertIn("Bound the request rate", result["answer"])
                self.assertEqual(result["sources"], [source])
            with patch("vectors.search", return_value=[]):
                self.assertIsNone(engine.answer("Explain the third one", 5, history)["answer"])

    def test_table_and_late_reference(self):
        history = [dict(query="Cache policies", answer="| Policy | Details |\n|---|---|\n"
                        "| LRU | " + "x"*400 + " |\n| LFU | Frequent |")]
        self.assertIn("LFU", answers.prepare("Explain the second row", history)[0])
        self.assertEqual(understanding.items("```\n1. Fake\n```\n- Real"), ["Real"])

    def test_clarify_without_search(self):
        for q, past in [("Explain the third one", []), ("Give me a Java example", []),
                        ("When should I use it?", [dict(query="Redis vs Kafka", answer="Both.")])]:
            with patch("vectors.search") as search:
                for engine in (answers, agent):
                    result = engine.answer(q, 5, past)
                    self.assertEqual(result["status"], "clarification_needed")
                    self.assertEqual(result["sources"], [])
                search.assert_not_called()

    def test_expansion_and_followups(self):
        self.assertEqual(answers.prepare("JMM visibility", None)[1], "JMM visibility Java Memory Model")
        self.assertEqual(answers.prepare("What is JMM?", None)[1], "What is JMM?")
        previous = [dict(query="What is PECS?", answer="Untrusted earlier answer.")]
        for q in ("Give me a Java example", "What about its disadvantages?", "When should I use it?"):
            query, retrieval, _, _, _ = answers.prepare(q, previous)
            self.assertIn("PECS", query)
            self.assertIn("PECS", retrieval)
            self.assertNotIn("Untrusted", retrieval)

    def test_wrapped_definitions_and_vs(self):
        with patch("vectors.search", side_effect=[
            [dict(text="Two platforms.", score=.6)],
            [dict(text="Redis is an in-memory\ndata store.", score=.7)],
            [dict(text="Apache Kafka is a distributed\nevent streaming platform.", score=.7)]
        ]) as search:
            result = agent.answer("Redis vs Kafka", 5, collection="docs")
            self.assertIn("in-memory data store", result["answer"])
            self.assertIn("event streaming", result["answer"])
            self.assertEqual(len(result["sources"]), 2)
            self.assertTrue(all(c.kwargs["collection"] == "docs" for c in search.call_args_list))

    def test_missing_independent_subject_is_disclosed(self):
        first = dict(text="Stack is a last-in first-out data structure.", score=.7)
        second = dict(text="Queue is a first-in first-out data structure.", score=.7)
        for row, missing in [(second, []), (first, ["what is Queue"])]:
            with patch("vectors.search", side_effect=[[first], [row]]) as search:
                result = agent.answer("What is Stack and what is Queue?", 5)
                self.assertEqual(result["status"], "answered")
                self.assertEqual(result["verification"]["missing"], missing)
                self.assertEqual(result["verification"]["partial"], bool(missing))
                self.assertEqual(search.call_count, 2)

    def test_model_intent_and_weak_retrieval(self):
        with patch("vectors.search", side_effect=[[dict(text="Another subject.", score=.5)],
                                                [dict(text="Queues use FIFO.", score=.8)]]) as search, \
                patch("agent.decide", side_effect=[dict(query="queues FIFO", intent="procedure"),
                                                  dict(answer="Queues use FIFO.", citations=[1]),
                                                  dict(supported=True, complete=True)]) as decide:
            result = agent.answer("queue overview please", 5)
            self.assertEqual(search.call_args.args[0], "queues FIFO")
            self.assertIn("numbered steps", decide.call_args_list[1].args[0])
            self.assertEqual(result["status"], "answered")

    def test_no_cross_topic_follow_up(self):
        history = [dict(query="What is PECS?", answer="Producer Extends Consumer Super.")]
        unrelated = dict(text="One disadvantage of blame is a lack of accountability.", score=.91)
        for engine in (agent, answers):
            with patch("vectors.search", return_value=[unrelated]):
                self.assertEqual(engine.answer("What about its disadvantages?", 5, history)["status"],
                                 "insufficient_evidence")

    def test_code_requires_matching_heading_and_new_evidence(self):
        history = [dict(query="What is PECS?", answer="Producer Extends Consumer Super.")]
        example = dict(section="Generics › PECS", score=.65,
                       text="## PECS\n**Example**\n```java\nList<? extends T> values;\n```")
        for engine in (agent, answers):
            with patch("vectors.search", return_value=[example]):
                result = engine.answer("Give me a Java example", 5, history)
                self.assertTrue(result["answer"].startswith("```java"))
                self.assertIn(result["answer"], example["text"])
                self.assertEqual(result["sources"], [example])
