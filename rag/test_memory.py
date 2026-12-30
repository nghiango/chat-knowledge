import unittest
from unittest.mock import patch

import agent
import answers
import memory


class MemoryTests(unittest.TestCase):
    def test_topic_switch_and_return_after_four_topics(self):
        history = [memory.snapshot("Redis use cases", [], "1. Cache\n2. Sessions")]
        self.assertEqual(history[0]["intent"], "Overview")
        self.assertIsNone(answers.prepare("Why does Kafka retry?", history)[3])
        for name in ["JMM", "Kafka", "Java", "PECS"]:
            history.append(memory.snapshot("What is " + name + "?", history, "Definition"))
        self.assertEqual(answers.prepare("How does it work?", history)[3], "PECS")
        self.assertIsNone(answers.prepare("What is JVM?", history)[3])
        query = "Back to Redis, explain the second one"
        self.assertEqual(answers.prepare(query, history)[:3], ("Explain Redis Sessions", "Redis Sessions", None))
        self.assertEqual(memory.snapshot(query, history, "Details")["topic"], "Redis Sessions")
        self.assertTrue(answers.prepare("Back to SQL, explain it", history)[4])

    def test_code_and_table_labels(self):
        entry = memory.snapshot("Spring Boot", [], "```java\ncache.get(key);\n```")
        self.assertEqual(entry["code"], "java get")
        self.assertIn("Spring Boot", entry["entities"])
        self.assertIn("java get", answers.prepare("Explain that code", [entry])[1])
        table = memory.snapshot("Policies", [], "|Name|Details|\n|---|---|\n|LRU|old|\n|LFU|rare|")
        self.assertIn("LFU", answers.prepare("Explain the second row", [table])[0])

    def test_no_evidence_from_memory(self):
        history = [memory.snapshot("Redis use cases", [], "1. Cache\n2. Sessions")]
        for engine in (agent, answers):
            with patch("vectors.search", return_value=[]) as search:
                response = engine.answer("Explain the second one", 5, history, collection="Cache")
                self.assertEqual(search.call_args.kwargs["collection"], "Cache")
                self.assertFalse(response["sources"])
                self.assertIsNone(response["answer"])
