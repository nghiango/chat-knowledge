import unittest
from unittest.mock import patch

import adaptive
import answers
import diagnostics
import evaluate_adaptive


def source(text, key="guide"):
    return dict(text=text, filename="guide.md", score=.8, documentId=key)


def result(text):
    return dict(status="answered", answer=text, sources=[source(text)])


EMPTY = dict(status="insufficient_evidence", answer=None, sources=[])


class AdaptiveTests(unittest.TestCase):
    def test_direct_definition_does_not_call_agent_or_emit_draft(self):
        events = []
        with patch("vectors.search", return_value=[source("A queue is a collection of pending tasks.")]), \
                patch("agent.answer") as agent:
            data = diagnostics.run(adaptive, "What is a queue?", 5, [], None, events.append, True)
        agent.assert_not_called()
        self.assertEqual(data["mode"], "adaptive")
        self.assertEqual(data["diagnostics"]["routing"]["route"], "classic")
        self.assertEqual(data["searches"], 1)
        self.assertFalse(any(e["type"] == "draft" for e in events))

    def test_escalation_keeps_scope_and_history_without_publishing_rejected_answer(self):
        events = []
        history = [dict(query="What is a queue?", answer="A queue holds work.")]
        def reviewed(query, limit, past, scope, publish, *, trace, deadline):
            self.assertIs(past, history)
            self.assertEqual((query, limit, scope), ("Why buffer work?", 3, "notes"))
            trace.record(query, [], [])
            return EMPTY
        with patch("vectors.search", return_value=[source("A queue can buffer work.")]), \
                patch("answers.generate", return_value=dict(supported=False)), \
                patch("agent.answer", side_effect=reviewed):
            data = diagnostics.run(adaptive, "Why buffer work?", 3, history, "notes", events.append, True)
        self.assertEqual(data["searches"], 2)
        self.assertEqual(data["diagnostics"]["routing"]["route"], "escalated")
        self.assertEqual(data["status"], "insufficient_evidence")
        self.assertNotIn("memory", data)
        self.assertEqual([e["route"] for e in events], ["classic", "escalated"])

    def test_multi_part_bypasses_classic(self):
        for q in ["Redis vs Kafka", "What is a queue? What is a stack?"]:
            with patch("answers.answer") as classic, patch("agent.answer", return_value=EMPTY) as agent:
                data = diagnostics.run(adaptive, q, 5, None, "notes", enabled=True)
                classic.assert_not_called()
                agent.assert_called_once()
                self.assertEqual(data["diagnostics"]["routing"]["route"], "agentic")

    def test_ambiguous_followup_and_empty_scope_do_not_trigger_new_search(self):
        with patch("vectors.search", return_value=[]), patch("agent.answer") as agent:
            self.assertEqual(adaptive.answer("Explain the third one", 5)["status"], "clarification_needed")
            self.assertIsNone(adaptive.answer("Does this exist?", 5)["answer"])
            agent.assert_not_called()

    def test_short_explanation_conflict_and_partial(self):
        self.assertEqual(adaptive.escalation("Why cache data?", result("Caching makes data faster."), []),
                         "short_explanation")
        r = result("Loans last 14 days.")
        self.assertEqual(adaptive.escalation("How long are loans?", r, [source("Loans last 30 days.", "b")]),
                         "conflict")
        r["verification"] = {"partial": True}
        self.assertEqual(adaptive.escalation("How long are loans?", r, []), "partial")

    def test_quote_repair_only_accepts_literal_words_in_markdown_prose(self):
        text = "The cache **expires after ten minutes** by default."
        draft = dict(supported=True, answer="Ten minutes.", quotes=["The cache expires after ten minutes by default."])
        self.assertEqual(answers.verify(draft, [source(text)])["sources"][0]["text"], text)
        for altered in [text.replace("expires", "never expires"), text.replace("ten", "five"),
                        "```md\n" + text + "\n```"]:
            self.assertIsNone(answers.verify(draft, [source(altered)]))
        self.assertIsNone(answers.verify(draft, [dict(source(text), filename="guide.txt")]))

    def test_cancellation_stops_before_retrieval(self):
        def cancel(event):
            raise BrokenPipeError()
        with patch("vectors.search") as search, self.assertRaises(BrokenPipeError):
            adaptive.answer("Which queue?", 5, publish=cancel)
        search.assert_not_called()

    def test_comparison_counts_probes_separately(self):
        row = dict(passed=True, probe=False, routing=dict(route="classic"), status="answered",
                   ms=5, invalidCitations=[])
        data = evaluate_adaptive.summarize([row, dict(row, probe=True, status="insufficient_evidence")])
        self.assertEqual((data["study"], data["passed"], data["correctAbstentions"]), (1, 1, 1))
        self.assertEqual(data["routes"], {"classic": 2})
