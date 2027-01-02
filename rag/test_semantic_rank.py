import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from evaluate_semantic_rank import Replay
import rank_report
import semantic_rank as rank
from test_study import run, sample


def hit(text, filename="guide.md"):
    return dict(filename=filename, score=.7, text=text)


def reverse(query, hits):
    return list(reversed(hits))


class SemanticTests(unittest.TestCase):
    def test_scoped_slots_and_eligible_only(self):
        rows = [hit("first"), hit("second", "b.pdf"), dict(hit("weak"), score=.01), hit("last")]
        def check(q, selected):
            self.assertEqual([rows[0],rows[3]], selected)
            return selected[::-1]
        ranked = rank.prioritize("where are results", rows, check)
        self.assertEqual(ranked, [rows[3],rows[1],rows[2],rows[0]])
        self.assertEqual(rows[0]["text"], "first")

    def test_defer_duplicates_and_preserve_negation(self):
        rows = [hit("A cache entry expires after two hours."),
                hit("A cache entry expires after two hours."),
                hit("A cache entry never expires after two hours."),
                hit("A different topic.")]
        result = rank.prioritize("cache expiry", rows, lambda q, hits: hits)
        self.assertIs(result[-1],rows[1])
        self.assertIs(result[1],rows[2])
        self.assertEqual(len(result),len(rows))

    def test_no_crossing_window_or_pinned_definition(self):
        rows = [hit("Topic item "+str(i)) for i in range(rank.WINDOW+3)]
        with patch("ranking.extract", return_value=("definition","answer")):
            ranked = rank.prioritize("topic", rows, reverse)
        self.assertIs(ranked[0], rows[0])
        self.assertIs(ranked[1], rows[rank.WINDOW-1])
        self.assertEqual(ranked[rank.WINDOW:],rows[rank.WINDOW:])
        rows[0]["structure"] = "outline"
        self.assertIs(rank.prioritize("topic", rows, reverse), rows)

    def test_override_and_guards(self):
        with patch.object(rank, "LOCAL", False), patch("rerank.URL", ""), patch.object(rank,"encoder",return_value=reverse):
            self.assertFalse(rank.active("test"))
            with rank.enabled():
                self.assertTrue(rank.active("test"))
                self.assertFalse(rank.active("OPS-19 detail"))
                self.assertFalse(rank.active("test\nhistory"))
                with patch("rerank.URL", "example"):
                    self.assertFalse(rank.active("test"))
            self.assertFalse(rank.active("test"))

    def test_local_fallback_and_benchmark_strict(self):
        rows = [hit("first"),hit("second")]
        with patch.object(rank, "_local", None), patch.object(rank,"encoder",side_effect=ValueError):
            with self.assertLogs(level="WARNING"):
                self.assertIs(rank.apply("topic",rows), rows)
            with self.assertRaises(ValueError):
                with rank.enabled():
                    self.fail("invalid scorer")

    def test_same_candidate_replay_reset(self):
        replay = Replay()
        rows = [hit("private A"),hit("private B")]
        replay.observe(rows,rows[::-1],rows[::-1])
        replay.observe(rows,rows,rows)
        case = dict(kind="definition", markers=("private","b"))
        result = replay.measure(case)
        self.assertEqual(result["original"]["top"], .5)
        self.assertEqual(result["encoder"]["top"], 1)
        self.assertNotIn("private", json.dumps(result))
        self.assertIsNone(replay.measure(case))


class RankingReportTests(unittest.TestCase):
    def setUp(self):
        row = dict(sample(), topRecall=.5, firstRecall=1)
        self.left = dict(run(row), planning=False, variant="baseline")
        replay = {k:dict(top=1,five=1,duplicates=0) for k in ("original","encoder","diverse")}
        right = dict(row, replay=replay, passed=False, outcome="generation gap")
        self.right = dict(run(right), planning=False, variant="cross")

    def test_reject_mismatched_pairs(self):
        for override in (dict(variant="baseline"), dict(planning=True), dict(corpus="other"),
                         dict(model="other"), dict(cases=[]), dict(cases=self.left["cases"])):
            with self.assertRaises(ValueError):
                rank_report.compare(self.left, dict(self.right, **override))

    def test_publish_reports(self):
        with TemporaryDirectory() as folder, patch("builtins.print"):
            directory = Path(folder)
            for data in (self.left, self.right):
                (directory/f"study-{data['variant']}.json.tmp").write_text(json.dumps(data))
            rank_report.publish(directory)
            report = (directory/"study-ranking.md").read_text()
            self.assertIn("Lost (1) — Jav-01", report)
            self.assertIn("Same candidates (1 questions)", report)
            self.assertTrue((directory/"study-cross.json").is_file())
