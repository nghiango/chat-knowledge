import json
from io import BytesIO
from time import monotonic
import unittest
from unittest.mock import patch

import adaptive
import diagnostics
import recovery


Q = "Why add random jitter to Redis cache expiration times?"
LINE = "Randomized TTL offsets stagger cache expiration and prevent simultaneous reloads."
HIT = dict(documentId="one", filename="cache.md", relativeFolder="redis", score=.8, text=LINE)
EMPTY = dict(status="insufficient_evidence", answer=None, sources=[])


def selected(ids):
    return BytesIO(json.dumps(dict(message=dict(content=json.dumps(dict(ids=ids))))).encode())


class RecoveryTests(unittest.TestCase):
    def test_rewrite_preserves_topic_and_handles_inflections(self):
        phrase, groups = recovery.rewrite(Q, "")
        self.assertIn("redis", phrase)
        self.assertIn("ttl", phrase)
        self.assertEqual(len(recovery.covered(groups, LINE)), 2)
        self.assertIsNone(recovery.rewrite(Q, LINE))
        self.assertIsNone(recovery.rewrite("Why do lockers contain clocks?", ""))

    def test_skip_specific_lookups_formatting_and_unrelated_questions(self):
        for q in ("How does TTL work in shard X-77?", "How does Redis TTL work in 2026?",
                  "Why use TTL?\nFollow-up", "What is a mutex?", "How does @Bean injection work?",
                  "Why does the cache fail?"):
            self.assertIsNone(recovery.rewrite(q, ""))

    def test_scoped_retry_reuses_verified_source_only(self):
        events = []
        with patch("vectors.search", side_effect=[[], [HIT]]) as search, \
                patch("answers.urlopen", return_value=selected([1])), \
                patch("agent.decide", return_value=dict(complete=True)), patch("agent.answer") as agent:
            result = diagnostics.run(adaptive, Q, 5, [], "private", events.append, True)
        self.assertEqual([c.kwargs["collection"] for c in search.call_args_list], ["private", "private"])
        agent.assert_not_called()
        self.assertEqual(result["answer"], LINE)
        self.assertEqual(result["sources"], [HIT])
        self.assertEqual(result["searches"], 2)
        self.assertEqual(result["diagnostics"]["routing"]["reason"], "recovered")
        self.assertEqual([e["route"] for e in events], ["classic", "recovery"])
        self.assertNotIn(LINE, json.dumps(result["diagnostics"]))

    def test_unsupported_selection_and_reviewer_failure_preserve_refusal(self):
        for ids, verdict in [([2], dict(complete=True)), ([], {}), ([1], dict(complete="true")),
                             ([1], dict(complete=False)), ([1], TimeoutError())]:
            with patch("vectors.search", side_effect=[[], [HIT]]), \
                    patch("answers.urlopen", return_value=selected(ids)), \
                    patch("agent.decide", side_effect=[verdict]):
                result = adaptive.answer(Q, 5)
                self.assertIsNone(result["answer"])
                self.assertEqual(result["sources"], [])

    def test_weak_or_wrong_format_hits_cannot_support_an_answer(self):
        with patch("vectors.search", return_value=[dict(HIT, score=.01), dict(HIT, filename="cache.txt")]), \
                patch("answers.extract_retry") as extract:
            self.assertIsNone(recovery.recover(Q, EMPTY, None, diagnostics.Trace(Q), monotonic()+60, None))
            extract.assert_not_called()

    def test_existing_answer_requires_material_improvement(self):
        for improves in [True, False]:
            with patch("vectors.search", return_value=[HIT]), patch("answers.urlopen", return_value=selected([1])), \
                    patch("agent.decide", return_value=dict(complete=True, improves=improves)):
                result = recovery.recover(Q, dict(answer="TTL sets an expiration."), None,
                                          diagnostics.Trace(Q), monotonic()+60, None)
                self.assertEqual(bool(result), improves)

    def test_budget_and_disconnect_stop_recovery(self):
        def cancel(_):
            raise BrokenPipeError()
        with patch("vectors.search") as search:
            self.assertIsNone(recovery.recover(Q, EMPTY, None, diagnostics.Trace(Q), monotonic()+5, None))
            with self.assertRaises(BrokenPipeError):
                recovery.recover(Q, EMPTY, None, diagnostics.Trace(Q), monotonic()+60, cancel)
            search.assert_not_called()

    def test_followup_does_not_rewrite_and_conflicts_are_rejected(self):
        with patch("answers.answer", return_value=EMPTY), patch("recovery.recover") as retry:
            adaptive.answer(Q, 5, history=[dict(query="Redis?", answer="Yes.")])
            retry.assert_not_called()
        with patch("vectors.search", return_value=[HIT]), patch("answers.urlopen", return_value=selected([1])), \
                patch("claims.conflicts", return_value=["conflict"]), patch("agent.decide") as review:
            self.assertIsNone(recovery.recover(Q, EMPTY, None, diagnostics.Trace(Q), monotonic()+60, None))
            review.assert_not_called()

    def test_named_service_requires_matching_source_even_with_synonyms(self):
        for query in ("Why add TTL jitter to Larch?", "why add TTL jitter to Larch?"):
            with patch("vectors.search", return_value=[HIT]), patch("answers.extract_retry") as extract:
                self.assertIsNone(recovery.recover(query, EMPTY, None, diagnostics.Trace(query),
                                                  monotonic()+60, None))
                extract.assert_not_called()

    def test_rejected_replacement_keeps_focused_answer(self):
        original = dict(status="answered", answer="TTL defines an expiration.", sources=[HIT])
        def classic(*args, trace):
            trace.record(Q, [HIT], [HIT])
            return EMPTY
        with patch("answers.answer", side_effect=classic), patch("completeness.review", return_value=original), \
                patch("vectors.search", return_value=[HIT]), patch("answers.urlopen", return_value=selected([1])), \
                patch("agent.decide", return_value=dict(complete=True, improves=False)):
            data = diagnostics.run(adaptive, Q, 5, [], None, enabled=True)
        self.assertEqual(data["answer"], original["answer"])
        self.assertEqual(data["diagnostics"]["routing"]["route"], "focused")
        self.assertEqual(data["searches"], 2)

    def test_preflight_excludes_ungrounded_quantity_before_selection(self):
        wrong = dict(HIT, text="Jitter spreads cache expiration by exactly 15 minutes.")
        with patch("vectors.search", return_value=[wrong, HIT]), \
                patch("answers.extract_retry", return_value=None) as select:
            recovery.recover(Q, EMPTY, None, diagnostics.Trace(Q), monotonic()+60, None)
            self.assertEqual(select.call_args.args[1], [(LINE, HIT)])

    def test_why_question_prefers_the_explanation_over_a_formula(self):
        example = "TTL jitter changes the cache expiration using a random value."
        reason = "Apply TTL jitter to prevent synchronized cache expiration."
        with patch("vectors.search", return_value=[dict(HIT, text=example), dict(HIT, text=reason)]), \
                patch("answers.extract_retry", return_value=None) as select:
            recovery.recover(Q, EMPTY, None, diagnostics.Trace(Q), monotonic()+60, None)
            self.assertEqual(select.call_args.args[1][0][0], reason)
