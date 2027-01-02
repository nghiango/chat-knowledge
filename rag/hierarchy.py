"""Revision-scoped Markdown maps over verified chunks, including legacy indexes."""
import re
from bisect import bisect_right
from dataclasses import dataclass

import sections

LIST = re.compile(r"\b(use[ -]cases|types|patterns|features|advantages|disadvantages|benefits|"
                  r"policies|strategies|collectors|semantics|behaviors|modes|options|steps|"
                  r"methods|principles|categories|examples|components|levels|algorithms|"
                  r"commands|structures|operations|parameters|properties|limitations)\b", re.I)
PREFIX = re.compile(r"^(?:(?:what|which) are|list|show me|give me)\s+", re.I)
ITEM = re.compile(r"^ *(?:[-*+] |\d+[.)] )\S")
NUMBER = re.compile(r"^\d+[.)] +")
GENERICS = {"the", "a", "of", "for", "in", "and", "common", "different", "main", "real", "world"}


def words(value):
    value = re.sub(r"['’]s\b", "", value.casefold())
    return set(re.findall(r"[\w+#]+", value)) - GENERICS


PAGE = re.compile(r"\s+(?:page|página|trang)\s+([1-9]\d{0,5})[?.]?$", re.I)
LANGUAGE_TERMS = {
    "use cases": ("casos de uso", "cas d'utilisation", "cas d’utilisation", "trường hợp sử dụng"),
    "types": ("tipos", "các loại"),
    "features": ("características", "fonctionnalités", "tính năng"),
    "advantages": ("ventajas", "avantages", "ưu điểm"),
    "strategies": ("estrategias", "stratégies", "chiến lược"),
    "eviction policies": ("políticas de expulsión", "politiques d'éviction", "chính sách loại bỏ"),
}
LOCAL_PREFIX = re.compile(r"^(?:cuáles son|quels sont|quelles sont|liste|enumera|liệt kê) +", re.I)


def page_number(query):
    match = PAGE.search(query.strip())
    return int(match[1]) if match else 1


def canonical(text):
    text = text.casefold().strip("¿? .")
    text = LOCAL_PREFIX.sub("", text)
    localized = False
    for label, phrases in LANGUAGE_TERMS.items():
        for phrase in phrases:
            if phrase in text:
                text = text.replace(phrase, label)
                localized = True
    if localized:
        text = re.sub(r"\b(?:los|las|les|de|del|pour|du|des|các|của|cho|là gì)\b", " ", text)
    return " ".join(text.split())


def request(query):
    text = canonical(PAGE.sub("", query.strip()))
    if "\n" in query or re.match(r"^(why|how|when|compare|explain|describe|what is)\b", text, re.I):
        return set()
    if not (LIST.search(text) or PREFIX.match(text)):
        return set()
    terms = words(PREFIX.sub("", text))
    return terms if 2 <= len(terms) <= 12 else set()


@dataclass(eq=False)
class Node:
    start: int
    end: int
    depth: int
    path: str
    line: str
    parent: object
    children: list


def document_map(doc):
    nodes, stack = [], []
    for pos, path in doc.starts[1:]:
        if nodes and nodes[-1].start == pos:
            continue
        line = doc.text[pos:pos+512].partition("\n")[0]
        match = sections.HEADING.match(line)
        if not match:
            continue
        depth = len(match[1])
        while stack and stack[-1].depth >= depth:
            stack.pop().end = pos
        parent = stack[-1] if stack else None
        node = Node(pos, len(doc.text), depth, path, line, parent, [])
        if parent:
            parent.children.append(node)
        nodes.append(node)
        stack.append(node)
    return nodes


def title_terms(title):
    title = canonical(NUMBER.sub("", title.strip()))
    return words(PREFIX.sub("", re.split(r": | — | \(", title, maxsplit=1)[0]))


def match_score(node, terms):
    title = title_terms(node.path.split(" › ")[-1])
    if terms and title == terms:
        return 3
    if "strategies" in terms and "patterns" in title and (
            terms - {"strategies"} == title - {"architectural", "patterns"}):
        return 1
    if not node.parent or not title:
        return 0
    # Match a qualified request such as "Redis eviction policies" under "Redis".
    missing = terms - title
    if missing and missing <= words(node.parent.path) and title <= terms and LIST.search(node.line):
        return 2
    if (missing and missing <= words(node.parent.path) and len(title & terms) >= 2
            and LIST.search(node.line) and len(title - terms) <= 2):
        return 1
    if "types" in terms and "behaviors" in title:
        if (terms - {"types"}) <= (title | words(node.parent.path)) and title - {"behaviors"} <= terms:
            return 1
    return 0


def table(lines, i):
    if i+1 >= len(lines) or "|" not in lines[i]:
        return None
    cells = lines[i+1].strip().strip("|").split("|")
    if len(cells) < 2 or not all(re.fullmatch(r"\s*:?-+:?\s*", c) for c in cells):
        return None
    j = i+2
    while j < len(lines) and "|" in lines[j] and not sections.HEADING.match(lines[j]):
        j += 1
    if j > i+2:
        return j


def list_groups(lines, i):
    """Keep a parent, wrapped prose and indented sub-items together."""
    indent = len(lines[i]) - len(lines[i].lstrip())
    groups = []
    j = i
    while j < len(lines):
        line = lines[j]
        depth = len(line) - len(line.lstrip())
        if not line.strip():
            if j+1 == len(lines) or not (ITEM.match(lines[j+1]) or lines[j+1].startswith(" ")):
                break
        elif depth == indent and ITEM.match(line):
            groups.append([])
        elif depth <= indent or sections.FENCE.match(line):
            break
        groups[-1].append(line)
        j += 1
    return ["".join(group) for group in groups], j


def paginate(kind, header, items, end, page):
    # Repeat headers. Split only at complete source units.
    pages, group, size = [], [], len(header)
    for item in items:
        if len(item) + len(header) > 12000:
            return None
        if group and (size + len(item) > 4800 or len(group) >= 40):
            pages.append(group)
            group, size = [], len(header)
        group.append(item)
        size += len(item)
    if group:
        pages.append(group)
    if not pages or page > len(pages):
        return None
    return kind, (header + "".join(pages[page-1])).rstrip("\n"), end, len(pages)


def outline(children, node, page):
    if len(children) >= 2:
        return paginate("outline", node.line + "\n", [child.line + "\n" for child in children],
                        children[-1].start + len(children[-1].line), page)


def extract(doc, node, page=1):
    """Return source lines only, never infer content from sibling names."""
    children = [child for child in node.children if "](" not in child.line]
    numbered = [c for c in children if NUMBER.match(c.path.split(" › ")[-1])]
    if len(numbered) >= 2:
        return outline(numbered, node, page)
    end = node.children[0].start if node.children else node.end
    body = doc.text[node.start:end]
    lines = body.splitlines(keepends=True)
    _, fences = sections.boundaries(body)
    offset = 0
    blocks = []
    skip = 0
    for i, line in enumerate(lines):
        inside = any(a <= offset < b for a, b in fences)
        offset += len(line)
        if inside or i < skip:
            continue
        stop = table(lines, i)
        header = node.line + "\n\n"
        if stop:
            kind = "table"
            header += "".join(lines[i:i+2])
            items = lines[i+2:stop]
        elif ITEM.match(line) and not (i and ITEM.match(lines[i-1])):
            kind = "list"
            items, stop = list_groups(lines, i)
            if len(items) < 2:
                continue
        else:
            continue
        skip = stop
        if "](" not in "".join(lines[i:stop]):
            blocks.append((kind, header, items, node.start + offset - len(line) + sum(map(len, lines[i:stop]))))
    if blocks:
        # Keep distinct lists and tables on separate pages with their own headers.
        remaining, total, chosen = page, 0, None
        for block in blocks:
            first = paginate(*block, 1)
            if not first:
                return None
            count = first[-1]
            if 1 <= remaining <= count:
                chosen = first if remaining == 1 else paginate(*block, remaining)
            total += count
            remaining -= count
        return (*chosen[:3], total) if chosen else None
    if len(children) >= 2:
        return outline(children, node, page)
    # Preserve an exact question heading with its answer for synthesis.
    if body[len(node.line):].strip():
        return "section", body[:2400], min(end, node.start+2400), 1


def structured_hit(doc, node, row, page=1):
    result = extract(doc, node, page)
    if not result:
        return None
    kind, text, end, total = result
    if page > total:
        return None
    first = bisect_right(doc.ends, node.start)
    return dict(row, section=node.path, structure=kind, text=text, chunkIndex=first,
                sectionPage=page, sectionPages=total,
                contextStart=first, contextEnd=bisect_right(doc.ends, end-1))


def render(hit):
    lines = hit["text"].splitlines()
    if hit["structure"] == "outline":
        items = [sections.HEADING.match(line)[2] for line in lines[1:]]
        if not all(NUMBER.match(item) for item in items):
            items = ["- " + item for item in items]
        content = "\n".join(items)
    else:
        content = "\n".join(lines[1:]).strip()
    title = NUMBER.sub("", hit["section"].split(" › ")[-1])
    return "**" + title + "**\n\n" + content


def enrich(doc, nodes, hit, words_in_query):
    """Add bounded parent context and a local map for the search planner."""
    index = hit["chunkIndex"]
    left, right = doc.offsets[index], doc.ends[index]
    node = next((n for n in nodes if n.path == hit.get("section") and n.start < right and left < n.end), None)
    if not node:
        return
    family = node.children or (node.parent.children if node.parent else [])
    if family:
        hit["relatedSections"] = [n.path.split(" › ")[-1] for n in family if n != node][:8]
    if "contextStart" not in hit:
        return
    # A row in a later chunk needs the header and delimiter to retain its meaning.
    if "|" in hit["text"]:
        limit = node.children[0].start if node.children else node.end
        body = doc.text[node.start:limit]
        lines = body.splitlines(keepends=True)
        _, fences = sections.boundaries(body)
        pos = node.start
        for i, line in enumerate(lines):
            stop = table(lines, i)
            if stop and not any(a <= pos-node.start < b for a, b in fences):
                end = pos + sum(map(len, lines[i:stop]))
                if pos < right and end > left:
                    rows = lines[i+2:stop]
                    if end-pos > 4200:
                        rows = sorted(rows, key=lambda r: len(words(r) & words_in_query), reverse=True)[:6]
                    block = "".join(lines[i:i+2] + rows)
                    if len(block) <= 4400:
                        hit.update(text=node.line + "\n\n" + block, contextStart=min(index, bisect_right(doc.ends, node.start)),
                                   contextEnd=max(index, bisect_right(doc.ends, end-1)))
                        return
            pos += len(line)
    if node.parent:
        parent = node.parent
        intro = doc.text[parent.start:parent.children[0].start].strip()
        if (len(intro) <= 450 and intro and not FENCE_IN_TEXT.search(intro)
                and words(parent.line) & words_in_query and hit["contextStart"] >= bisect_right(doc.ends, parent.start)):
            hit.update(text=intro + "\n\n" + hit["text"], contextStart=bisect_right(doc.ends, parent.start))


FENCE_IN_TEXT = re.compile(r"^\s*(?:```|~~~)", re.M)
