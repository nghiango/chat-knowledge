import sqlite3
import unittest
from contextlib import closing

import ranking


def ranked(query, *rows):
    with closing(sqlite3.connect(":memory:")) as db:
        candidates = [dict(text=text, score=score) for text, score in rows]
        db.execute("CREATE VIRTUAL TABLE passages USING fts5(body)")
        db.executemany("INSERT INTO passages(body) VALUES (?)", [(r["text"],) for r in candidates])
        return ranking.hybrid(db, candidates, query, 5, range(1, len(rows)+1))


class RankingTests(unittest.TestCase):
    def test_keyword_bonus_and_raw_score(self):
        hits = ranked('café OR "*)', ("Restaurant", .55), ("Café menu", .50))
        self.assertEqual(hits[0], dict(text="Café menu", score=.50))

    def test_identifier_uses_token_boundaries(self):
        hits = ranked("INC-12", ("INC-123", .99), ("inc-12: delayed", .01))
        self.assertEqual(hits[0]["text"], "inc-12: delayed")
        self.assertFalse(ranking.matches_id("INC-12", "INC-123"))

    def test_deduplication_and_empty_terms(self):
        hits = ranked("???", ("First passage", .90), ("FIRST\npassage", .89), ("Other", .87))
        self.assertEqual([h["text"] for h in hits], ["First passage", "Other"])

    def test_partial_japanese_match(self):
        hits = ranked("京都までの行き方", ("沖縄の旅", .6), ("東京から京都まで新幹線", .55))
        self.assertIn("京都", hits[0]["text"])

    def test_overlap_preserves_conflicting_facts(self):
        text = "The city library lends books and magazines for two weeks. " * 3
        hits = ranked("library", ("Notice: " + text, .99), (text, .98),
                      (text.replace("two", "four"), .97))
        self.assertEqual(len(hits), 2)
        self.assertIn("four", hits[1]["text"])

    def test_buried_explanation_beats_links_and_high_cosine(self):
        distractors = [(f"| [ABC](#a) | [ABC](#b) | [ABC](#c) | {i}", .75) for i in range(40)]
        definition = "The Abstract Base Class (ABC) defines a common interface for subclasses."
        hits = ranked("What is abc?", *distractors, (definition, .08))
        self.assertEqual(hits[0]["text"], definition)
        self.assertEqual(ranking.evidence("What is abc?", hits[0]), "definition")
        self.assertEqual(ranking.evidence("What is abc?", hits[1]), "excluded navigation")

    def test_definition_boundaries_and_question_intent(self):
        for query, text in [
            ("What is JVM?", "JVMTI is a tooling interface for the VM."),
            ("What is JMM?", "[JMM is a concurrency specification.](link)"),
            ("What is JMM?", "```text\nJMM is a fabricated code sample.\n```"),
            ("When was JMM introduced?", "JMM is a concurrency specification."),
            ("What is a Kafka producer?", "Producer sends messages to an SNS topic.")
        ]:
            self.assertFalse(ranking.extract(query, dict(text=text))[0])

    def test_diagnostics_are_opt_in(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE VIRTUAL TABLE passages USING fts5(body)")
            db.execute("INSERT INTO passages(body) VALUES ('PECS is a guideline for bounds.')")
            row = dict(text="PECS is a guideline for bounds.", score=.1)
            result, = ranking.hybrid(db, [row], "What is PECS?", 1, [1], diagnostics=True)
            scores = result["scores"]
            self.assertAlmostEqual(scores["hybrid"], sum(scores[k] for k in
                                   ("semantic", "keyword", "cosine", "adjustments")))
            self.assertEqual(result["ranking"], dict(vectorRank=1, keywordRank=1, navigation=False,
                                                     evidence="definition", eligible=True))
