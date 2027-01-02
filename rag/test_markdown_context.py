import unittest

import answers
import evaluate_markdown
import focus
import hierarchy
import markdown_context as context
import sections


def hit(text, index=0, **fields):
    return dict(documentId="guide", filename="guide.md", chunkIndex=index,
                score=.75, text=text, **fields)


def document(*parts):
    doc = sections.Document([dict(text=text, section="") for text in parts])
    doc.nodes = hierarchy.document_map(doc)
    return doc


class MarkdownContextTests(unittest.TestCase):
    def assert_location(self, doc, result):
        self.assertTrue(evaluate_markdown.valid(result, {"guide": ("guide.md", doc)}))

    def test_wrapped_explanation_and_consequence_verify_against_original(self):
        raw = "The client retries the operation\nwith exponential backoff.\n\nThis avoids overloading the server."
        source = hit(raw)
        question = "Why does client backoff avoid overloading the server?"
        text = " ".join(raw.split())
        self.assertIn((text, source), focus.candidates(question, [source]))
        verified = answers.verify(dict(supported=True, quotes=[text], answer=text), [source])
        self.assertEqual(verified["sources"], [source])

    def test_prose_respects_fences_and_topic_boundaries(self):
        text = "Read the first rule.\n\n## Second\nThis applies elsewhere.\n~~~~\nFake.\n~~~\nStill fake.\n~~~~"
        self.assertEqual(list(context.prose(text)), ["Read the first rule.", "This applies elsewhere."])

    def test_table_header_follows_a_late_row_in_a_heading_free_document(self):
        header = "| Method | Result |\n| --- | --- |\n"
        rows = "| plain | ordinary result |\n"*180
        row = "| `putIfAbsent` | Keep the existing mapping |\n"
        doc = document(header, rows, row)
        result = hit(row, 2)
        context.enrich(doc, result, "How does putIfAbsent work?")
        self.assertEqual(result["text"], header+row)
        self.assertEqual((result["contextStart"], result["contextEnd"]), (0,2))
        self.assert_location(doc, result)
        self.assertEqual(answers.bounded([result], "How does putIfAbsent work?")[0]["text"].strip(),
                         (header+row).strip())

    def test_table_does_not_borrow_unrelated_headers_or_fenced_data(self):
        text = "~~~\n| A | B |\n|---|---|\n| NX | fake |\n~~~\n\nCommand | Meaning\n---|---\nNX | only if absent\n"
        self.assertEqual(context.table_window(text, {"nx"}, 200),
                         "Command | Meaning\n---|---\nNX | only if absent\n")

    def test_neighbor_requires_same_parent_and_shared_terms(self):
        first = "## Retry\nRetry failed requests with backoff.\n"
        other = "## Consequences\nBackoff protects the server during retry storms.\n"
        doc = document("# Requests\n", first, other, "# Other\nRetry server backoff.")
        for i, text, section in [(1, first, "Retry"), (2, other, "Consequences")]:
            result = hit(text, i, section="Requests › "+section)
            context.enrich(doc, result, "Why use backoff for retry storms?")
            self.assertIn("protects the server", result["text"])
            self.assertIn("failed requests", result["text"])
            self.assertEqual((result["contextStart"], result["contextEnd"]), (1,2))
            self.assert_location(doc, result)
        for second in ("# Other\n"+other, "## Unrelated\nBackoff.\n", "## Retry backoff?\nDifferent question.\n"):
            result = hit(first, 1, section="Requests › Retry")
            context.enrich(document("# Requests\n", first, second), result, "Why retry with backoff?")
            self.assertEqual(result["text"], first)

    def test_exact_priority_respects_case_boundaries_and_evidence(self):
        for symbol in ["@Qualifier", "hashCode", "PECS", "wait()", "`my_key`"]:
            q = "How does "+symbol+" work?"
            exact = hit("Use "+symbol+" for this operation.")
            unrelated = hit("Use "+symbol.strip("`")+"Extra for a different operation.")
            weak = dict(exact, score=.01)
            self.assertEqual(context.exact_order(q, [unrelated, exact, weak]), [exact, unrelated, weak])

    def test_scoped_index_skips_other_collections_and_stale_revisions(self):
        import json
        from pathlib import Path
        import struct
        import tempfile
        from unittest.mock import patch
        import vectors

        embedding = struct.pack("f", 1.)*vectors.DIM
        query = "How does putIfAbsent work?"
        with tempfile.TemporaryDirectory() as root, patch.object(vectors, "ROOT", Path(root)), \
                patch.object(vectors, "embed", side_effect=lambda texts: [embedding]*len(texts)), \
                patch.object(vectors, "query_vector", return_value=embedding):
            for key in ("current", "stale", "outside"):
                directory = Path(root)/key
                directory.mkdir()
                (directory/"name").write_text(key+".md")
                (directory/"collection").write_text("other" if key == "outside" else "notes")
                (directory/"content").touch()
                parts = ["Operation | Meaning\n---|---\n", "putIfAbsent | Keep the existing mapping\n"]
                data = json.dumps([dict(index=i, text=t, page=1) for i,t in enumerate(parts)]).encode()
                (directory/"chunks.json").write_bytes(data)
                vectors.index(key, data)
                if key == "stale":
                    (directory/"chunks.json").write_bytes(data+b" ")
            results = vectors.search(query, 5, collection="notes", markdown_query=query)
            self.assertEqual({r["documentId"] for r in results}, {"current"})
            self.assertEqual(len(results), 1)
            self.assertTrue(all("Operation | Meaning" in r["text"] for r in results))

    def test_legacy_overlap_keeps_anchor_inside_table_range(self):
        # Legacy chunks can both contain the complete table at their overlap.
        shared = "Column | Meaning\n---|---\nNX | Only if absent\n".ljust(149)+"\n"
        doc = sections.Document([dict(text="# Redis\n"+shared), dict(text=shared+"More context.")])
        doc.nodes = hierarchy.document_map(doc)
        self.assertEqual(doc.offsets[1], len("# Redis\n"))
        result = hit(shared, 1, section="Redis", contextStart=0, contextEnd=1)
        hierarchy.enrich(doc, doc.nodes, result, {"nx"})
        self.assert_location(doc, result)
        context.enrich(doc, result, "What does NX mean?")
        self.assert_location(doc, result)
