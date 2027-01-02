import unittest

import passage


def row(text, score=.65, section=""):
    return dict(text=text, score=score, section=section, scores={})


class PassageTests(unittest.TestCase):
    def test_context_can_promote_result_without_changing_cosine_or_membership(self):
        hits = [row("Cache setup"), row("Cache expiry policy", .53, "Guide › Cache expiry")]
        hits.extend(row(str(i)) for i in range(3))
        hits.append(row("Cache expiry policy", .99, "Cache expiry policy"))
        result = passage.order("Cache expiry policy", hits)
        self.assertIs(result[0], hits[1])
        self.assertEqual(result[0]["score"], .53)
        self.assertEqual(result[0]["scores"]["originalRank"], 2)
        self.assertCountEqual(result[:5], hits[:5])
        self.assertIs(result[5], hits[5])

    def test_source_backed_acronym(self):
        hits = [row("ABC usage"), row("ABC usage. Abstract Base Class (ABC)")]
        self.assertIs(passage.order("ABC usage", hits)[0], hits[1])
        hits[1]["text"] = "ABC usage. Some Other Thing (ABC)"
        self.assertIs(passage.order("ABC usage", hits)[0], hits[0])

    def test_protected_requests(self):
        for query in ("INC-12 status", "earlier\ncache policy", "What is cache?"):
            hits = [row("Cache is a temporary store for frequently used values."), row(query)]
            self.assertIs(passage.order(query, hits), hits)
        hits = [dict(row("summary"), structure=True), row("cache policy")]
        self.assertIs(passage.order("cache policy", hits), hits)

    def test_weak_or_missing_scores_and_navigation_cannot_jump_ahead(self):
        for hit in (row("cache policy", .29), row("cache policy", None),
                    row("cache policy ]( ]( ](")):
            hits = [row("cache"), hit]
            self.assertEqual(passage.order("cache policy", hits), hits)

    def test_known_alias_can_match_full_words_without_literal_acronym(self):
        hits = [row("Spring DI"), row("Spring dependency injection")]
        self.assertIs(passage.order("Spring DI benefits", hits)[0], hits[1])
        hits[1]["text"] = "Spring dependency injections"
        self.assertIs(passage.order("Spring DI benefits", hits)[0], hits[0])

    def test_winning_passage_does_not_reshuffle_supporting_evidence(self):
        hits = [row("cache expiry policy"), row("cache"), row("cache expiry")]
        self.assertEqual(passage.order("cache expiry policy", hits), hits)

    def test_answered_examples_beat_prompt_lists_and_empty_answers(self):
        hits = [row("- What is caching?\n- How does caching work?\n- Why use caching?"),
                row("Q: How does caching work?\nA:"),
                row('### How does caching work?\n??? question "Reveal answer"\n    Store a reusable copy.')]
        result = passage.order("How does caching work?", hits)
        self.assertIs(result[0], hits[2])
        self.assertEqual(result[1:], hits[:2])
        self.assertEqual(passage.answer_support(hits[1]["text"], {"caching"}), 0)
        self.assertGreater(passage.answer_support("**Q: Cache?**\nA: A local copy.", {"cache"}), 0)

    def test_study_prompt_cannot_displace_single_term_definition(self):
        hits = [row("Cache overview"), row("Q: What is cache?\nA: See the glossary.", section="Cache")]
        self.assertIs(passage.order("What is cache?", hits), hits)
