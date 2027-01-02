"""Bounded, source-backed Markdown context for Adaptive explanations."""
from bisect import bisect_right
import re

import hierarchy
import ranking
import sections


def technical(query):
    """Explicit symbols, inline code, acronyms and mixed-case API names."""
    patterns = r"`([^`\n]{1,64})`|(?<!\w)(@[A-Za-z_]\w*|[A-Z]{2,}\b|[a-zA-Z]+[A-Z]\w+|\w+\(\))"
    return [a or b for a, b in re.findall(patterns, query)][:6]


def exact_order(query, hits):
    terms = [re.compile(r"(?<!\w)" + re.escape(s) + r"(?!\w)") for s in technical(query)]
    if not terms:
        return hits
    # Reorder eligible Markdown only. Keep other formats and their positions intact.
    eligible = [h for h in hits if h["filename"].lower().endswith(".md")
                and ranking.evidence(query, h) in ranking.ACCEPTED]
    ranked = iter(sorted(eligible, key=lambda h: sum(bool(t.search(h["text"])) for t in terms), reverse=True))
    return [next(ranked) if h in eligible else h for h in hits]


def table_window(text, terms, size):
    """Keep a matched row and its own column names, even for a long table."""
    lines = text.splitlines(keepends=True)
    _, fences = sections.boundaries(text)
    best = None
    pos = 0
    for i, line in enumerate(lines):
        end = hierarchy.table(lines, i)
        if end and not any(a <= pos < b for a, b in fences):
            header = "".join(lines[i:i+2])
            for row in lines[i+2:end]:
                score = len(terms & set(ranking.terms(row)))
                if score and len(header)+len(row) <= size and (not best or score > best[0]):
                    best = score, header + row
        pos += len(line)
    return best[1] if best else None


def enrich(doc, hit, query):
    terms = set(ranking.terms(query)) - {"should", "does", "can", "explain", "use", "why"}
    index = hit["chunkIndex"]
    left, right = doc.offsets[index], doc.ends[index]
    if "|" in hit["text"] and "|" in doc.text[left:right]:
        # Reconstruct the table from this section, including heading-free documents.
        start = doc.positions[bisect_right(doc.positions, left)-1]
        end = next((p for p in doc.positions if p >= right), len(doc.text))
        if end-start <= 100000:
            body = doc.text[start:end]
            lines = body.splitlines(keepends=True)
            _, fences = sections.boundaries(body)
            pos = start
            for i, line in enumerate(lines):
                stop = hierarchy.table(lines, i)
                if stop and not any(a <= pos-start < b for a, b in fences):
                    block = "".join(lines[i:stop])
                    if pos < right and pos+len(block) > left:
                        window = table_window(block, terms, 1100)
                        if window:
                            hit.update(text=window, contextStart=min(index, bisect_right(doc.ends, pos)),
                                       contextEnd=max(index, bisect_right(doc.ends, pos+len(block)-1)))
                            return
                pos += len(line)
    if not hit.get("section") or len(hit["text"]) >= 900 or "|" in hit["text"]:
        return
    node = next((n for n in doc.nodes if n.path == hit["section"] and n.start < right and left < n.end), None)
    if not node or not node.parent or node.children or "?" in node.line:
        return
    siblings = node.parent.children
    at = siblings.index(node)
    for other in siblings[at+1:at+2] + siblings[max(0, at-1):at]:
        if other.children or "?" in other.line or other.end-other.start > 600:
            continue
        extra = doc.text[other.start:other.end].strip()
        if (len(hit["text"])+len(extra)+2 > 1100 or hierarchy.FENCE_IN_TEXT.search(extra)
                or "|" in extra or re.search(r"(?im)^\s*(?:\*\*)?Q\d*:", extra)):
            continue
        shared = terms & set(ranking.terms(extra))
        if len(shared) < 2 or not shared & set(ranking.terms(hit["text"])):
            continue
        hit.update(text=hit["text"].rstrip()+"\n\n"+extra,
                   contextStart=min(hit.get("contextStart", index), bisect_right(doc.ends, other.start)),
                   contextEnd=max(hit.get("contextEnd", index), bisect_right(doc.ends, other.end-1)))
        return


def prose(text):
    """Join soft wraps and keep a short explanation with its preceding paragraph."""
    _, fences = sections.boundaries(text)
    pos = 0
    paragraph = []
    previous = ""
    for raw in text.splitlines(keepends=True) + ["# "]:
        line = raw.strip()
        blocked = (any(a <= pos < b for a, b in fences) or line.startswith(("#", "|", ">", "<", "???", "//"))
                   or "](" in line or sections.QUESTION.match(line))
        pos += len(raw)
        bullet = re.match(r"^(?:[-*+]|\d+[.)])\s+", line)
        if blocked or bullet or not line or (paragraph and paragraph[-1].endswith((".", "!", "?"))):
            if paragraph:
                current = " ".join(paragraph)
                if current.endswith((".", "!")):
                    yield current
                    if (previous and len(previous)+len(current) < 500
                            and re.match(r"(?i)^(this|that|it|these|therefore|otherwise|as a result|because|so)\b", current)):
                        yield previous+" "+current
                    previous = current
                else:
                    previous = ""
                paragraph = []
            if blocked or bullet:
                previous = ""
        if line and not blocked:
            paragraph.append(line[bullet.end():] if bullet else line)
