import unittest
from unittest.mock import patch

import answers


@patch("answers.vectors.search")
@patch("answers.generate")
class AnswerTests(unittest.TestCase):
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
