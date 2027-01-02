import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import adaptive
import diagnostics
from knowledge_gap import Audit
import vectors


WAIT = "Why should a Java thread call wait inside a loop?"


class GapTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(directory)
        vector = struct.pack("f", 1.) * vectors.DIM
        self.enterContext(patch.object(vectors, "ROOT", self.root))
        self.enterContext(patch.object(vectors, "embed", side_effect=lambda texts: [vector]*len(texts)))
        self.enterContext(patch.object(vectors, "query_vector", return_value=vector))

    def index(self, key, text, collection="main", stale=False):
        folder = self.root/key
        folder.mkdir()
        (folder/"content").touch()
        (folder/"name").write_text(key+".md")
        (folder/"collection").write_text(collection)
        data = json.dumps([dict(index=0, text=text, page=1)]).encode()
        (folder/"chunks.json").write_bytes(data+b" " if stale else data)
        vectors.index(key, data)

    def ask(self, q, scope="main"):
        with patch("answers.generate") as generate, patch("agent.answer") as agent:
            result = diagnostics.run(adaptive, q, 5, [], scope, enabled=True)
            generate.assert_not_called()
            agent.assert_not_called()
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["sources"], [])
        self.assertNotIn("memory", result)
        return result["diagnostics"]["gap"]

    def test_empty_and_unindexed_scopes(self):
        self.index("removed", "Key INC-27 is active.", stale=True)
        self.index("private", "Key INC-27 is active.", collection="other")
        gap = self.ask("What is INC-27?")
        self.assertEqual((gap["kind"], gap["indexedDocuments"]), ("empty_scope", 0))
        self.assertEqual(gap["related"], [])

    def test_missing_identifier_is_exact_and_does_not_leak_other_collections(self):
        self.index("current", "INC-270 was resolved. Never repeat this text.")
        self.index("private", "INC-27 was resolved.", collection="other")
        self.index("stale", "INC-27 is active.", stale=True)
        gap = self.ask("Who owns INC-27?")
        self.assertEqual((gap["kind"],gap["missing"],gap["indexedDocuments"]), ("missing",["inc-27"],1))
        self.assertEqual(gap["related"], [])
        self.assertNotIn("resolved", json.dumps(gap))

    def test_incomplete_wait_notes_stop_before_generation(self):
        self.index("thread", "A Java thread can call Object.wait() while inside a loop.")
        gap = self.ask(WAIT)
        self.assertEqual(gap["kind"], "missing")
        self.assertIn("condition recheck", gap["missing"])
        self.assertIn("wake-up behavior", gap["missing"])

    def test_scattered_terms_do_not_claim_one_complete_passage(self):
        self.index("thread", "A Java thread can wait.")
        self.index("predicates", "Recheck the predicate after a notification.")
        gap = self.ask(WAIT)
        self.assertEqual(gap["kind"], "fragmented")
        self.assertEqual(gap["missing"], [])

    def test_retrieval_miss_links_only_current_scoped_notes(self):
        self.index("guide", "Redwood clock calibration. Internal prose.")
        self.index("other", "Redwood clock calibration.", collection="other")
        self.index("old", "Redwood clock calibration.", stale=True)
        audit = Audit("How does Redwood clock calibration work?")
        vectors.search(audit.query, 1, collection="main", audit=audit)
        result = audit.explain([], [])
        self.assertEqual(result["kind"], "retrieval")
        self.assertEqual([d["documentId"] for d in result["related"]], ["guide"])
        self.assertNotIn("Internal prose", json.dumps(result))
        self.assertEqual(audit.explain([dict(text="Redwood clock calibration.")],
                                       [dict(event="verification_failed")])["kind"], "verification")

    def test_exact_match_can_replace_irrelevant_shortlist(self):
        self.index("guide", "Service INC-27 belongs to the library team.")
        audit = Audit("Who owns INC-27?")
        vectors.search(audit.query, 1, collection="main", audit=audit)
        selected = [dict(text="Other service")]
        self.assertFalse(audit.before(selected))
        self.assertTrue(audit.rescued)
        self.assertEqual(selected[0]["documentId"], "guide")

    def test_spans_require_proximity_and_exclude_code(self):
        audit = Audit(WAIT)
        text = "Every wait rechecks the predicate. A notification can be spurious."
        fenced = dict(text="```java\n"+text+"\n```")
        self.assertEqual(list(audit.spans([fenced])), [])
        self.assertFalse(list(audit.spans([dict(text=text.replace(". A", ".\n\nA"))])))
        self.assertEqual(list(audit.spans([dict(text=text)]))[0][0], text)

    def test_history_and_clarifications_do_not_echo_prior_turns(self):
        history = [dict(query="A previous question", answer="Private note")]
        result = diagnostics.run(adaptive, "Explain the third one", 5, history, None, enabled=True)
        self.assertIsNone(result["diagnostics"]["gap"])
        self.assertNotIn("Private note", json.dumps(result["diagnostics"]))

    def test_unquoted_synonyms_remain_eligible_for_normal_answering(self):
        self.index("notes", "TTL determines expiry.")
        audit = Audit("How does expiration work?")
        hits = vectors.search(audit.query, 1, collection="main", audit=audit)
        self.assertFalse(audit.before(hits))
        self.assertTrue(audit.selected)
        self.assertIsNone(diagnostics.Trace("test").result(dict(status="answered", sources=hits))
                          ["diagnostics"]["gap"])
