from io import BytesIO
import json
import unittest
from unittest.mock import patch

import agent
import answers
import diagnostics
import evaluate_generation
import evaluate_markdown
import focus
import runtime


def hit(text, score=.7):
    return dict(filename="guide.md", documentId="a", chunkIndex=0, score=score, text=text)


def response(ids):
    return BytesIO(json.dumps(dict(message=dict(content=json.dumps(dict(ids=ids))))).encode())


class ContextTests(unittest.TestCase):
    query = "Why does cache invalidation prevent stale reads?"
    sentence = "Cache invalidation removes an old value before the next read."

    def test_late_rule_and_consequence_remain_verbatim(self):
        text = "Unrelated paragraph.\n"*100 + self.sentence + "\nThis prevents stale reads."
        for excerpt in (answers.bounded([hit(text)], self.query)[0]["text"],
                        focus.window(self.query, text)):
            self.assertIn(self.sentence, excerpt)
            self.assertIn("This prevents stale reads.", excerpt)
            self.assertIn(excerpt, text)
            self.assertLessEqual(len(excerpt), 1100)

    def test_protected_queries(self):
        for q in ["What is Java?", "Draw a Mermaid flowchart", "INC-15 status", "earlier\nquestion"]:
            self.assertFalse(focus.enabled(q, hit("notes")))
        self.assertFalse(focus.enabled(self.query, dict(hit("passage"), structure="table")))

    def test_candidate_lines_skip_code_and_deduplicate(self):
        source = hit("```java\nCache invalidation examples do not explain this.\n```\n- " + self.sentence)
        self.assertEqual(focus.candidates(self.query, [source, source]), [(self.sentence, source)])

    def test_strict_index_validation(self):
        for ids in [[True], [0], [2], [], [1, 1, 1, 1], ["1"]]:
            with patch("answers.urlopen", return_value=response(ids)):
                self.assertIsNone(answers.extract_retry(self.query, [(self.sentence, hit(self.sentence))]))

    def test_bad_quote_retries_with_only_source_text(self):
        source = hit(self.sentence)
        draft = dict(answer="Invented", supported=True, quotes=["not in the source"])
        with patch("vectors.search", return_value=[source]), patch("answers.generate", return_value=draft), \
                patch("answers.urlopen", return_value=response([1])):
            result = diagnostics.run(answers, self.query, 5, [], None, enabled=True)
        self.assertEqual(result["answer"], self.sentence)
        self.assertEqual(result["sources"], [source])
        self.assertEqual([step["event"] for step in result["diagnostics"]["steps"]],
                         ["context", "verification_failed", "extract_retry", "extracted"])
        self.assertNotIn(self.sentence, str(result["diagnostics"]))

    def test_decline_is_final(self):
        with patch("vectors.search", return_value=[hit(self.sentence)]), \
                patch("answers.generate", return_value=dict(supported=False)), \
                patch("answers.extract_retry") as retry:
            self.assertIsNone(answers.answer(self.query, 5)["answer"])
            retry.assert_not_called()

    def test_trace_stages_do_not_disclose_source(self):
        trace = evaluate_markdown.CoverageTrace(self.query, ["cache", "absent"])
        trace.record(self.query, [hit(self.sentence)], [])
        self.assertEqual(trace.steps[0]["matched"], 1)
        self.assertNotIn(self.sentence, str(trace.steps))

    def test_model_comparison_reuses_identical_passages(self):
        seen = []
        def generate(q, context, history):
            seen.append((runtime.chat_model(), id(context)))
            return dict(supported=False)
        docs = {"a": ("guide.md", type("Doc", (), {"text": "test"})())}
        with patch("evaluate_markdown.snapshot") as snapshot, \
                patch("runtime.diagnostics", return_value=dict(chatChoices=runtime.CHAT_CHOICES)), \
                patch("evaluate_markdown.CASES", {"Java": []}), \
                patch("answers.generate", side_effect=generate), \
                patch("vectors.search", return_value=[hit(self.sentence)]) as search, patch("sys.stderr"):
            snapshot.return_value.__enter__.return_value = docs
            report = evaluate_generation.compare()
        search.assert_called_once()
        self.assertEqual(len(set(i for _, i in seen)), 1)
        self.assertEqual(tuple(model for model, _ in seen), runtime.CHAT_CHOICES)
        self.assertNotIn(self.sentence, str(report))

    def test_agent_recovery_requires_independent_review(self):
        source = hit(self.sentence)
        for complete in [False, True]:
            with patch("vectors.search", return_value=[source]), \
                    patch("agent.decide", side_effect=[dict(query=""), dict(answer="", citations=[]),
                                                       dict(complete=complete, supported=True)]) as decide, \
                    patch("answers.urlopen", return_value=response([1])):
                result = agent.answer(self.query, 5)
            self.assertEqual(result["answer"], self.sentence if complete else None)
            self.assertEqual(decide.call_count, 3)

    def test_agent_single_search_budget_does_not_add_recovery(self):
        with patch("vectors.search", return_value=[hit(self.sentence)]), \
                patch("agent.decide", return_value=dict(answer="", citations=[])), \
                patch("answers.extract_retry") as retry:
            self.assertIsNone(agent.answer(self.query, 5, search_budget=1)["answer"])
            retry.assert_not_called()
