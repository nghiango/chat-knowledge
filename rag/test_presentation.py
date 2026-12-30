import unittest

import answers
import presentation as style


class PresentationTests(unittest.TestCase):
    def test_styles(self):
        for query, expected in [
            ("How do I build a queue?", "procedure"), ("Why does visibility matter?", "reason"),
            ("Stack vs Queue", "comparison"), ("How to fix an error?", "diagnosis"),
            ("When should I use a stack?", "choice"), ("Define PECS", "definition"),
            ("Describe the architecture", "architecture"), ("Who wrote it?", "fact")
        ]:
            with self.subTest(query=query):
                self.assertEqual(style.intent(query), expected)
        self.assertIn("Markdown table", style.prompt("Compare Stack and Queue"))
        self.assertNotIn("Markdown table", style.prompt("What is PECS?"))
        self.assertGreater(style.budget("Explain PECS in detail"), style.budget("Define PECS"))
        self.assertIn("one sentence", style.prompt("Briefly explain PECS"))

    def test_clean_prose(self):
        self.assertEqual(style.clean("Use a queue. Use a queue."), "Use a queue.")
        self.assertEqual(style.clean("Use a queue. Here is an example:"), "Use a queue.")
        self.assertEqual(style.clean("Use a queue.\n\nIn summary, use a queue."), "Use a queue.")
        self.assertEqual(style.clean("Here is an example:"), "")

    def test_preserve_literals(self):
        for text in ("Here is an example:\n```java\nrun();\nrun();\n```",
                     "~~~mermaid\nflowchart LR\n A --> B\n~~~",
                     "| A | B |\n|---|---|\n| x | x |", "1. Run.\n2. Run."):
            self.assertEqual(style.clean(text), text)
        self.assertEqual(style.clean("```python\nprint(x)"), "")

    def test_quotes_are_still_checked(self):
        result = dict(supported=True, answer="A queue is FIFO. Here is an example:", quotes=["Fake"])
        source = dict(text="A queue is FIFO.")
        self.assertIsNone(answers.verify(result, [source]))
        result["quotes"] = [source["text"]]
        self.assertEqual(answers.verify(result, [source])["answer"], source["text"])
