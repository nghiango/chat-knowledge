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
