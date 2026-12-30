import unittest

import hierarchy
import sections


class HierarchyTests(unittest.TestCase):
    def match(self, query, *chunks):
        doc = sections.Document([dict(text=text) for text in chunks])
        nodes = hierarchy.document_map(doc)
        terms = hierarchy.request(query)
        node = max(nodes, key=lambda n: hierarchy.match_score(n, terms))
        if hierarchy.match_score(node, terms):
            return hierarchy.structured_hit(doc, node, {})

    def test_parent_and_versioned_heading(self):
        hit = self.match("Java garbage collectors", "# Garbage collection\n"
                         "## HotSpot Collectors in Java 21\n- Serial\n- Parallel\n")
        self.assertIn("Java 21", hierarchy.render(hit))
        self.assertIsNone(self.match("Java garbage collectors", "# Streams\n## Collectors\n- A\n- B"))

    def test_parent_qualified_table(self):
        hit = self.match("What are the Redis eviction policies?",
                         "# Redis\n## Eviction Policies\n| Policy | Target |\n|---|---|\n",
                         "| LRU | Old keys |\n", "| LFU | Rare keys |\n## Other\nNo.")
        self.assertEqual(hit["structure"], "table")
        self.assertEqual((hit["contextStart"], hit["contextEnd"]), (0, 2))
        rendered = hierarchy.render(hit)
        self.assertIn("| Policy | Target |", rendered)
        self.assertIn("| LFU | Rare keys |", rendered)
        self.assertNotIn("Other", rendered)

    def test_numbered_outline_precedes_summary_table(self):
        hit = self.match("Redis use cases", "# Redis Use Cases\n| A | B |\n|---|---|\n| x | y |\n"
                         "## 1. Sessions\n## 2. Quotas\n")
        self.assertEqual(hit["structure"], "outline")

    def test_plain_siblings_and_scope(self):
        text = "# Storage\n## Caching patterns\n### Read through\n#### Detail\n### Write back\n## Other\n"
        hit = self.match("List caching patterns", text)
        self.assertEqual(hierarchy.render(hit), "**Caching patterns**\n\n- Read through\n- Write back")
        self.assertIsNone(self.match("Caching patterns for games", text))
        self.assertIsNone(self.match("Why use caching patterns?", text))

    def test_fenced_content_and_bullets(self):
        hit = self.match("Queue features", "# Queue features\n```\n- Fake\n- Bad\n```\n- Durable\n- Ordered\n")
        self.assertEqual(hit["structure"], "list")
        self.assertNotIn("Fake", hit["text"])
        self.assertIn("- Ordered", hit["text"])

    def test_child_context_and_sibling_map(self):
        doc = sections.Document([dict(text="# Queue\nOrdered messages.\n"),
                                 dict(text="## Writes\nAppend.\n## Reads\nConsume.")])
        hit = dict(chunkIndex=1, section="Queue › Writes", contextStart=1, text="Append.")
        hierarchy.enrich(doc, hierarchy.document_map(doc), hit, {"queue", "writes"})
        self.assertEqual(hit["contextStart"], 0)
        self.assertEqual(hit["relatedSections"], ["Reads"])
        self.assertIn("Ordered messages.", hit["text"])
        self.assertNotIn("Consume", hit["text"])

    def test_late_table_row_keeps_header(self):
        doc = sections.Document([dict(text="# Queue\n| Name | Meaning |\n|---|---|\n"),
                                 dict(text="| X | Append |\n")])
        hit = dict(chunkIndex=1, section="Queue", contextStart=1, text="| X | Append |")
        hierarchy.enrich(doc, hierarchy.document_map(doc), hit, {"append"})
        self.assertIn("| Name | Meaning |", hit["text"])
        self.assertEqual(hit["contextStart"], 0)

    def pages(self, text):
        doc = sections.Document([dict(text=text)])
        node = hierarchy.document_map(doc)[0]
        return lambda page: hierarchy.structured_hit(doc, node, {}, page)

    def test_paginated_outline_and_verification(self):
        import answers
        get = self.pages("# Queue features\n" + "".join(f"## {i}. Feature {i}\n" for i in range(1, 86)))
        self.assertEqual(get(1)["sectionPages"], 3)
        self.assertIsNone(get(4))
        result = answers.direct_answer("Queue features page 2", [get(2)], None)
        self.assertIn("41. Feature 41", result["answer"])
        self.assertIn("page 3", result["answer"])
        self.assertNotIn("81. Feature", result["answer"])

    def test_multi_block_and_nested_items(self):
        get = self.pages("# Queue features\n- One\n  - Detail\n    continued\n- Two\n\nOther\n\n- Three\n- Four\n")
        self.assertIn("  - Detail\n    continued", get(1)["text"])
        self.assertEqual(get(1)["sectionPages"], 2)
        self.assertIn("- Three", get(2)["text"])
        self.assertNotIn("- One", get(2)["text"])

    def test_long_table_preserves_rows_and_headers(self):
        header = "Feature | Details\n:--- | ---:\n"
        rows = [f"{i} | " + "x"*180 + "\n" for i in range(54)]
        get = self.pages("# Queue features\n" + header + "".join(rows))
        pages = [get(i)["text"] for i in range(1, get(1)["sectionPages"]+1)]
        self.assertGreater(len(pages), 1)
        self.assertTrue(all(header in page for page in pages))
        self.assertEqual([r for page in pages for r in page.splitlines()[4:]], "".join(rows).splitlines())

    def test_language_aliases(self):
        for query in ["¿Cuáles son los casos de uso de Redis?", "Quels sont les cas d’utilisation de Redis ?",
                      "Liệt kê các trường hợp sử dụng của Redis trang 2"]:
            self.assertEqual(hierarchy.request(query), {"redis", "use", "cases"})
        self.assertEqual(hierarchy.page_number(query), 2)

    def test_fidelity_rejects_wrong_cells(self):
        from evaluate_hierarchy import faithful
        self.assertFalse(faithful("**Limits**\n| a | 20 |", "# Limits\n| a | 10 |"))
