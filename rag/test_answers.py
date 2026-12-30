import unittest
from unittest.mock import patch

import answers


@patch("answers.vectors.search")
@patch("answers.generate")
class AnswerTests(unittest.TestCase):
    def test_formatted_answers(self, generate, search):
        self.assertIn("```mermaid", answers.format_instruction("Show PECS with a Mermaid diagram"))
        self.assertIn("language tag", answers.format_instruction("Show me some Java code"))
        self.assertEqual("", answers.format_instruction("What is a status code?"))
        self.assertIsNone(answers.direct_answer("Show a flowchart", [], None))

    def test_no_evidence(self, generate, search):
        for hits in ([], [dict(score=0.1, text="irrelevant")]):
            search.return_value = hits
            self.assertEqual(answers.answer("question", 5)["status"], "insufficient_evidence")
        generate.assert_not_called()

    def test_unverified(self, generate, search):
        search.return_value = [dict(score=0.8, text="In 2020")]
        generate.return_value = dict(supported=False, answer="Unknown", quotes=["In 2020"])
        self.assertIsNone(answers.answer("when", 5)["answer"])
        for quotes in ([], ["In 2020", "invented"], [" "], None):
            generate.return_value = dict(supported=True, answer="In 2021", quotes=quotes)
            self.assertIsNone(answers.answer("when", 5)["answer"])

    def test_citations(self, generate, search):
        source = dict(score=0.7, documentId="actual", page=2, text="Built in\n2020.")
        search.return_value = [dict(score=0.9, text="Another passage"), source]
        generate.return_value = dict(supported=True, answer="2020", quotes=["Built in 2020."], documentId="fake")
        result = answers.answer("when", 20)
        self.assertEqual(result["sources"], [source])
        self.assertEqual(result["answer"], "2020")
        search.assert_called_once_with("when", 5, collection=None)

    def test_follow_up_uses_history_only_for_context(self, generate, search):
        previous = [dict(query="Tell me about bees", answer="They move pollen."),
                    dict(query="Tell me more", answer="They visit flowers.")]
        search.return_value = [dict(score=0.9, text="Flowers produce seeds.")]
        generate.return_value = dict(supported=True, answer="Pollen", quotes=["They move pollen."])
        self.assertIsNone(answers.answer("What do they move?", 5, previous)["answer"])
        self.assertIn("bees", search.call_args.args[0])
        self.assertEqual(generate.call_args.args[2], previous)
        answers.answer("Describe Saturn", 5, previous)
        search.assert_called_with("Describe Saturn", 5, collection=None)
        self.assertIsNone(generate.call_args.args[2])

    def test_multilingual_context_and_new_identifier(self, generate, search):
        previous = [dict(query="INC-12", answer="Delayed")]
        search.return_value = []
        for query in ("¿Y cuándo?", "Et pourquoi ?", "それはいつ？"):
            answers.answer(query, 3, previous)
            self.assertIn("INC-12", search.call_args.args[0])
        answers.answer("And INC-13?", 3, previous)
        search.assert_called_with("And INC-13?", 3, collection=None)

    def test_rejects_invented_number_with_valid_quote(self, generate, search):
        search.return_value = [dict(score=.9, text="The library opens at 9 am.")]
        generate.return_value = dict(supported=True, answer="It closes at 11 am.",
                                     quotes=["The library opens at 9 am."])
        self.assertEqual(answers.answer("When does it close?", 3)["status"], "insufficient_evidence")

    def test_invalid_quote_retries_with_focused_evidence(self, generate, search):
        hits = [dict(score=.71, text="The Java platform includes runtime tools."),
                dict(score=.43, text="Example source listing."),
                dict(score=.68, text="The JVM executes bytecode.")]
        search.return_value = hits
        generate.side_effect = [
            dict(supported=True, answer="Draft", quotes=["An invented quotation"]),
            dict(supported=True, answer="The JVM executes bytecode.", quotes=["The JVM executes bytecode."])
        ]
        result = answers.answer("What is java", 5, collection="docs", publish=lambda event: None)
        search.assert_called_once_with("What is java", 5, collection="docs")
        generate.assert_called_with("What is java", [hits[0], hits[2]], None, None)
        self.assertEqual(result["sources"], [hits[2]])
        self.assertEqual(result["status"], "answered")

    def test_truncated_json_retries_only_once(self, generate, search):
        import json
        search.return_value = [dict(score=.7, text="The JVM executes bytecode.")]
        generate.side_effect = json.JSONDecodeError("truncated", "{", 1)
        self.assertEqual(answers.answer("What is Java?", 5)["status"], "insufficient_evidence")
        self.assertEqual(generate.call_count, 2)

    def test_explicit_abstention_is_final(self, generate, search):
        search.return_value = [dict(score=.7, text="The library opens at nine.")]
        generate.return_value = dict(supported=False, answer="", quotes=[])
        self.assertIsNone(answers.answer("When does it close?", 5)["answer"])
        generate.assert_called_once()

    def test_low_cosine_definition_keeps_heading_and_citation(self, generate, search):
        hit = dict(score=.10, text="#### PECS — Producer Extends, Consumer Super\n\nPECS is a wildcard rule.")
        search.return_value = [hit]
        result = answers.answer("what is pecs?", 5)
        self.assertIn("Producer Extends, Consumer Super", result["answer"])
        self.assertEqual(result["sources"], [hit])
        generate.assert_not_called()

    def test_multiple_roles_are_cited_as_examples(self, generate, search):
        search.return_value = [
            dict(score=.28, text="Producer sends messages to topic partitions."),
            dict(score=.26, text="Producers publish events to a topic.")
        ]
        result = answers.answer("What is a producer?", 5)
        self.assertIn("Examples", result["answer"])
        self.assertEqual(result["sources"], search.return_value)
        generate.assert_not_called()

    def test_comparison_returns_rules_for_both_labels(self, generate, search):
        source = dict(section="IO", score=.8, text="## IO\n- Read: When loading a file, use a reader.\n"
                      "- Write: When saving a file, use a writer.")
        search.return_value = [source]
        answer = answers.answer("When should I read and write?", 5)
        self.assertIn("- **Read**", answer["answer"])
        self.assertIn("reader", answer["answer"])
        self.assertIn("writer", answer["answer"])
        self.assertEqual(answer["sources"], [source])
        generate.assert_not_called()
        self.assertIsNone(answers.paired_guidance("How do I read a file?", [source]))
