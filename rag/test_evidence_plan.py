from time import monotonic
import unittest
from unittest.mock import patch

import adaptive
import planned
import diagnostics
import evidence_plan as planner


Q = "Compare Cedar storage and Larch storage for recovery."
A = "Cedar storage uses a local snapshot for recovery."
B = "Larch storage replays the event log for recovery."
PICK = dict(left=1, right=1)
OK = dict(relevant=True, complete=True)


def hit(key, text):
    return dict(documentId=key, text=text, score=.9, filename=key+".md", chunkIndex=0)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.trace = diagnostics.Trace(Q)
        self.events = []
        self.groups = [[hit("a", A)], [hit("b", B)]]

    def attempt(self, decisions):
        with patch("vectors.search", side_effect=self.groups), patch("agent.decide", side_effect=decisions):
            return planner.attempt(Q, "books", self.trace, monotonic()+100, self.events.append)

    def test_explicit_preserves_dimension(self):
        self.assertEqual(planner.plan(Q, 0), ["Cedar storage recovery", "Larch storage recovery"])
        q = "How do Cedar and Larch differ in recovery?"
        a, b = planner.plan(q, 0)
        self.assertIn("recovery", a)
        self.assertIn("recovery", b)

    def test_rejects_guesses_and_duplicate_search(self):
        with patch("agent.decide", return_value=dict(first="Cedar guessed", second="Cedar")):
            self.assertIsNone(planner.plan("Why use Cedar when recovery fails?", monotonic()+10))

    def test_two_independent_scoped_searches_and_verified_stream(self):
        with patch("vectors.search", side_effect=self.groups) as search, \
                patch("agent.decide", side_effect=[PICK, OK]), patch("answers.answer") as classic:
            result = diagnostics.run(planned, Q, 5, [], "books", self.events.append, enabled=True)
        classic.assert_not_called()
        self.assertEqual([c.kwargs["collection"] for c in search.call_args_list], ["books"]*2)
        self.assertEqual([c.args[0] for c in search.call_args_list], planner.plan(Q, 0))
        self.assertEqual(result["diagnostics"]["routing"]["route"], "planned")
        self.assertEqual([c["citations"] for c in result["verification"]["claims"]], [[1],[2]])
        self.assertEqual(self.events, [dict(type="routing", route="planned")])
        self.assertEqual(result["answer"], A+"\n\n"+B)

    def test_distinct_excerpts_from_same_document(self):
        self.groups = [[hit("a", A+"\n\n"+B)]]*2
        result = self.attempt([PICK, OK])
        self.assertEqual([h["text"] for h in result["sources"]], [A, B])
        self.assertEqual({h["documentId"] for h in result["sources"]}, {"a"})

    def test_missing_side_stops_before_generation(self):
        self.groups[1][0]["filename"] = "other.txt"
        self.assertIsNone(self.attempt([]))
        self.assertEqual(self.trace.steps[-1]["event"], "fact_missing")

    def test_precheck_rejects_missing_and_invalid_locations(self):
        for invalid in (0, True, 2, "1"):
            self.assertIsNone(self.attempt([dict(left=invalid, right=1)]))

    def test_reject_bad_or_unsupported_claim(self):
        self.assertIsNone(self.attempt([PICK, dict(OK, relevant=False, answer="invented")]))
        self.assertIsNone(self.attempt([PICK, dict(OK, complete=False)]))
        self.assertIsNone(self.attempt([PICK, dict(OK, relevant=1)]))
        with patch("claims.conflicts", return_value=True):
            self.assertIsNone(self.attempt([PICK]))

    def test_fallback_isolated(self):
        original = dict(status="answered", answer=A, sources=[hit("a", A)])
        def fallback(*args, trace):
            self.assertFalse(trace.pool)
            return original
        with patch("vectors.search", side_effect=self.groups), patch("agent.decide", side_effect=TimeoutError), \
                patch("answers.answer", side_effect=fallback), patch("adaptive.escalation", return_value=None):
            result = planned.answer(Q, 5, trace=self.trace)
        self.assertEqual(result["answer"], A)
        self.assertEqual(self.trace.steps[-1]["event"], "plan_unavailable")

    def test_existing_adaptive_does_not_plan(self):
        with patch("evidence_plan.attempt") as attempt, patch("answers.answer", return_value=dict(
                status="clarification_needed", answer="Which?", sources=[])):
            self.assertEqual(adaptive.answer(Q, 5)["mode"], "adaptive")
            self.assertEqual(planned.answer(Q, 5)["mode"], "planned")
            attempt.assert_called_once()

    def test_history_and_format_skip(self):
        with patch("evidence_plan.attempt") as p, patch("answers.answer", return_value=dict(
                status="clarification_needed", answer="Which?", sources=[])):
            planned.answer(Q, 5, history=[dict(query="Cedar", answer=A)])
            p.assert_not_called()
        for q in [Q+" Answer in a table", "What is Cedar?", "Compare Cedar-789 and Larch-345"]:
            self.assertFalse(planner.eligible(q))

    def test_no_model_generated_text_can_enter_answer(self):
        result = self.attempt([dict(PICK, answer="invention"), dict(OK, answer="invention")])
        self.assertEqual(result["answer"], A+"\n\n"+B)
        self.assertTrue(all(r["method"] == "extract" for r in result["verification"]["claims"]))

    def test_reject_repeated_or_unrelated_excerpt(self):
        self.groups = [[hit("a", "Cedar and Larch both support recovery from saved data.")]]*2
        self.assertIsNone(self.attempt([PICK]))
        self.groups = [[hit("a", "The storage system uses snapshots for recovery.")]]*2
        self.assertIsNone(self.attempt([]))

    def test_deadline_and_cancellation(self):
        self.assertIsNone(planner.attempt(Q, None, self.trace, monotonic()+1))
        def cancel(event):
            raise BrokenPipeError()
        with self.assertRaises(BrokenPipeError):
            planner.attempt(Q, None, self.trace, monotonic()+100, cancel)
