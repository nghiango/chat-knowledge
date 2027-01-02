import json
import unittest
from unittest.mock import patch

import evaluate_semantic
import runtime
import semantic_review as review

Q = review.CASES["Spring"][4][0]
ROW = dict(question=Q, topic="Spring", passed=False, probe=False, invalidCitations=[])
HIT = dict(text="A singleton receives its prototype dependency once when it is initialized.")
RESULT = dict(status="answered", answer="It wires the prototype once at startup.", sources=[HIT])


class ReviewTests(unittest.TestCase):
    def test_supported_paraphrase_without_reference_leak(self):
        with patch("agent.decide", side_effect=[dict(claim1="supported"), dict(first=True, second=True)]) as model:
            grade = review.review(ROW, RESULT, [HIT])
        self.assertTrue(grade["passed"])
        self.assertEqual(grade["outcome"], "paraphrase")
        self.assertNotIn("second", model.call_args_list[0].args[1])
        self.assertNotIn("sources", model.call_args_list[1].args[1])
        self.assertFalse(ROW["passed"])
        self.assertEqual(grade["requirements"], [True, True])

    def test_partial_explanation_cannot_pass_on_one_requirement(self):
        for flags in [dict(first=True, second=False), dict(first=False, second=True)]:
            with patch("agent.decide", side_effect=[dict(claim1="supported"), flags,
                                                    dict(first=True, second=True)]):
                grade = review.review(ROW, RESULT, [HIT])
            self.assertEqual(grade["outcome"], "generation gap")
            self.assertEqual(grade["requirements"], list(flags.values()))
            self.assertFalse(grade["passed"])

    def test_limits_and_invalid_claim_mappings_are_ungraded(self):
        for data in [dict(RESULT, answer="An assertion. "*10),
                     dict(RESULT, verification=dict(claims=[dict(text=RESULT["answer"], citations=[3])]))]:
            with patch("agent.decide") as model:
                grade = review.review(ROW, data, [HIT])
            self.assertEqual(grade["outcome"], "ungraded")
            model.assert_not_called()


    def test_separate_citation_groups_and_contradiction(self):
        checks = [dict(text="One.", citations=[1]), dict(text="Two.", citations=[2])]
        result = dict(RESULT, answer="One. Two.", sources=[HIT, HIT], verification=dict(claims=checks))
        with patch("agent.decide", side_effect=[dict(claim1="supported", claim2="contradicted"),
                                                dict(first=True, second=True)]) as model:
            grade = review.review(dict(ROW, passed=True), result, [HIT])
        self.assertEqual(model.call_args_list[0].args[1]["claims"][1]["citations"], [2])
        self.assertFalse(grade["passed"])
        self.assertEqual(grade["outcome"], "claim support")

    def test_fake_number_overrides_reviewer(self):
        with patch("agent.decide", return_value=dict(claim1="supported")):
            self.assertEqual(review.check_claims(dict(RESULT, answer="It runs 17 times."))[0]["verdict"],
                             "unsupported")

    def test_invalid_location_and_negative_probes_never_promoted(self):
        with patch("agent.decide") as model:
            self.assertFalse(review.review(dict(ROW, invalidCitations=[1]), RESULT, [])["passed"])
            for expected in [True, False]:
                row = dict(ROW, probe=True, passed=expected)
                self.assertEqual(review.review(row, RESULT, [])["passed"], expected)
            model.assert_not_called()

    def test_failure_attribution(self):
        for cited, pool, expected in [(True, False, "generation gap"), (False, True, "source selection"),
                                      (False, False, "retrieval gap")]:
            replies = [dict(claim1="supported"), dict(first=True, second=False), dict(first=True, second=cited), dict(first=True, second=pool)]
            with patch("agent.decide", side_effect=replies):
                grade = review.review(ROW, RESULT, [HIT])
            self.assertEqual(grade["outcome"], expected)
            self.assertFalse(grade["passed"])
        with patch("agent.decide", return_value=dict(first=True, second=True)):
            abstain = dict(status="insufficient_evidence", answer=None, sources=[])
            self.assertEqual(review.review(ROW, abstain, [HIT])["outcome"], "abstention")

    def test_judge_failure_does_not_count_as_pass(self):
        for responses in [[{}, {}], [dict(claim1="supported"), dict(first=True, second="true")],
                          [TimeoutError(), TimeoutError()]]:
            with patch("agent.decide", side_effect=responses):
                grade = review.review(dict(ROW, passed=True), RESULT, [HIT])
            self.assertIsNone(grade["passed"])
            self.assertEqual(grade["outcome"], "ungraded")

    def test_no_private_text_in_saved_report_and_model_restored(self):
        before = runtime.chat_model()

        def generate(*, capture):
            with runtime.using_model("qwen3:4b"):
                capture(Q, RESULT, type("Trace", (), {"pool": [HIT]})())
            return dict(runs={"qwen3:4b": dict(cases=[ROW.copy()])})

        def judge(prompt, data, fields, deadline):
            self.assertEqual(runtime.chat_model(), evaluate_semantic.JUDGE)
            return dict(claim1="supported", first=True, second=True)

        with patch("runtime.diagnostics", return_value=dict(chatChoices=runtime.CHAT_CHOICES)), \
                patch("evaluate_adaptive.compare", side_effect=generate), patch("agent.decide", side_effect=judge):
            report = evaluate_semantic.compare()
        self.assertEqual(before, runtime.chat_model())
        self.assertNotIn(RESULT["answer"], json.dumps(report))
        self.assertNotIn(HIT["text"], json.dumps(report))
        self.assertEqual(report["runs"]["qwen3:4b"]["semanticMetrics"]["passed"], 1)
