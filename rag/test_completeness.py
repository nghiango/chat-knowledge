from time import monotonic
import unittest
from unittest.mock import patch

import adaptive
import completeness
import diagnostics


QUERY = "How does a cache reduce latency?"
HINTS = dict(subject="cache", mechanism="local copies", outcome="fewer round trips")
LINE = "A cache keeps local copies to reduce latency by avoiding network round trips."


def source(text, score=.8):
    return dict(filename="notes.md", documentId="abc", text=text, score=score)


def draft(text):
    return dict(status="answered", answer=text, sources=[source(text)])


class CompletenessTests(unittest.TestCase):
    def test_no_search_when_details_already_present_or_subject_invented(self):
        with patch("agent.decide", return_value=HINTS) as model:
            self.assertIsNone(completeness.plan(QUERY, LINE, monotonic()+30))
            model.return_value = dict(HINTS, subject="encryption")
            self.assertIsNone(completeness.plan(QUERY, "", monotonic()+30))

    def test_scoped_search_and_verified_excerpt_before_memory(self):
        events = []
        def classic(q, limit, history, collection, trace):
            first = draft("A cache can reduce latency.")
            trace.record(q, first["sources"], first["sources"])
            return first
        with patch("answers.answer", side_effect=classic), patch("agent.decide", return_value=HINTS), \
                patch("vectors.search", return_value=[source(LINE)]) as search, \
                patch("answers.extract_retry", return_value=draft(LINE)) as extract:
            result = diagnostics.run(adaptive, QUERY, 5, [], "personal", events.append, True)
        self.assertEqual(search.call_args.kwargs["collection"], "personal")
        self.assertIn("copies", search.call_args.args[0])
        self.assertEqual(extract.call_args.args[1], [(LINE, source(LINE))])
        self.assertEqual(result["answer"], LINE)
        self.assertEqual(result["searches"], 2)
        self.assertEqual([e["route"] for e in events], ["classic", "focused"])
        self.assertEqual(result["diagnostics"]["routing"]["route"], "focused")

    def test_hints_without_eligible_evidence_are_never_answers(self):
        trace = diagnostics.Trace(QUERY)
        trace.pool = [source("A cache can reduce latency.")]
        with patch("agent.decide", return_value=HINTS), \
                patch("vectors.search", return_value=[source(LINE, .01)]), \
                patch("answers.extract_retry") as extract:
            self.assertIsNone(completeness.review(QUERY, draft("A cache helps."), None, trace,
                                                  monotonic()+30, None))
            extract.assert_not_called()

    def test_timeout_and_cancel(self):
        trace = diagnostics.Trace(QUERY)
        trace.pool = [source(LINE)]
        args = (QUERY, draft("A cache helps."), None, trace, monotonic()+30)
        with patch("agent.decide", side_effect=TimeoutError):
            self.assertIsNone(completeness.review(*args, None))
        with patch("agent.decide", return_value=HINTS), patch("vectors.search") as search:
            with self.assertRaises(BrokenPipeError):
                completeness.review(*args, unittest.mock.Mock(side_effect=BrokenPipeError))
            search.assert_not_called()

    def test_skip_identifiers_and_followups(self):
        with patch("agent.decide") as model, patch("answers.answer", return_value=draft(LINE)):
            trace = diagnostics.Trace(QUERY)
            trace.pool = [source(LINE)]
            adaptive.answer(QUERY, 5, history=[dict(query="cache", answer="yes")], trace=trace)
            completeness.review("How does cache A-123 reduce latency?", draft("Cache"), None,
                                trace, monotonic()+30, None)
            model.assert_not_called()

    def test_exact_annotation_rows_exclude_code_and_similar_annotations(self):
        row = "| Choose one service | Use `@Preferred` | Pick the default service |"
        hit = source("\n".join([row.replace("Preferred", "PreferredOther"), "~~~", row, "~~~"]))
        self.assertEqual(completeness.annotation_rows("Preferred", [hit]), [])
        self.assertEqual(completeness.annotation_rows("Preferred", [source(row)]), [(row, source(row))])

    def test_annotation_search_retains_condition_and_effect(self):
        query = "How does @Preferred resolve service selection?"
        row = "| Choose one service | Use `@Preferred` | Pick the default service |"
        trace = diagnostics.Trace(query)
        trace.pool = [source("Service selection example.")]
        with patch("vectors.search", return_value=[source(row)]) as search, \
                patch("answers.extract_retry", return_value=draft(row)):
            data = completeness.review(query, draft("A service."), "notes", trace, monotonic()+30, None)
        search.assert_called_once_with("Preferred", 10, collection="notes", markdown_query=query)
        self.assertEqual(data["answer"], "Choose one service — Use `@Preferred` — Pick the default service")
        self.assertEqual(data["sources"][0]["text"], row)
