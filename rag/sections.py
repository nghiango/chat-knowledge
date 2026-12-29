"""Markdown boundaries and bounded retrieval context. Offsets refer to normalized source."""
import re
from bisect import bisect_right

HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)\s*$")
FENCE = re.compile(r"^\s*(```+|~~~+)")
QUESTION = re.compile(r"^\s*(?:\*\*)?(?:Q(?:uestion)?\d*:)\s+", re.I)
TOKENS = re.compile(r"[a-zA-Z0-9_]+|[^\s]")
SIZE = 1000
BUDGET = 320


def token_end(text, budget):
    # An estimate, independent of the selected local tokenizer.
    for match in TOKENS.finditer(text):
        cost = (len(match[0]) + 3) // 4
        if cost > budget:
            return match.start() + budget * 4
        budget -= cost
    return len(text)


def boundaries(text):
    """Yield section starts, inherited heading paths and fence ranges in one pass."""
    starts = [(0, "")]
    headings = []
    fences = []
    marker = ""
    offset = 0
    for line in text.splitlines(keepends=True):
        fence = FENCE.match(line)
        if marker:
            if fence and fence[1].startswith(marker) and not line[fence.end():].strip():
                fences.append((opening, offset + len(line)))
                marker = ""
        elif fence:
            marker, opening = fence[1], offset
        elif match := HEADING.match(line):
            depth = len(match[1])
            while headings and headings[-1][0] >= depth:
                headings.pop()
            headings.append((depth, re.sub(r"\s+#+$", "", match[2]).strip()[:120]))
            starts.append((offset, " › ".join(h[1] for h in headings)))
        elif QUESTION.match(line):
            starts.append((offset, " › ".join(h[1] for h in headings)))
        offset += len(line)
    if marker:
        fences.append((opening, len(text)))
    return starts, fences


def markdown(text):
    starts, fences = boundaries(text)
    starts.append((len(text), ""))
    f = 0
    for (start, path), (stop, _) in zip(starts, starts[1:]):
        while start < stop:
            # Keep short sections and question/answer pairs intact.
            window = text[start:min(start + 1600, stop)]
            end = start + token_end(window, BUDGET)
            if end < stop:
                end = min(end, start + SIZE)
                for delimiter in ("\n\n", "\n", ". ", " "):
                    pos = text.rfind(delimiter, start + (end-start)//2, end)
                    if pos >= 0:
                        end = pos + len(delimiter)
                        break
            while f < len(fences) and fences[f][1] <= start:
                f += 1
            while f < len(fences) and fences[f][0] < end:
                left, right = fences[f]
                if right > end:
                    if left > start:
                        end = left
                    elif right - start <= 2400 and token_end(text[start:right], 640) == right-start:
                        end = right
                    break
                f += 1
            part = text[start:end]
            if part.strip():
                yield path, part
            start = end


class Document:
    """Resolve child offsets back to the section without rewriting a legacy index."""

    def __init__(self, chunks):
        self.offsets = []
        self.ends = []
        parts = []
        size = 0
        for i, chunk in enumerate(chunks):
            value = chunk["text"]
            overlap = 0
            if i and "section" not in chunk and chunks[i-1]["text"][-150:] == value[:150]:
                overlap = 150
            self.offsets.append(size - overlap)
            parts.append(value[overlap:])
            size += len(value) - overlap
            self.ends.append(size)
        self.text = "".join(parts)
        self.starts, _ = boundaries(self.text)
        self.positions = [s[0] for s in self.starts]

    def locate(self, index, query_words, anchor=""):
        left, right = self.offsets[index], self.ends[index]
        first = bisect_right(self.positions, left) - 1
        last = bisect_right(self.positions, right - 1) - 1

        def bounds(n):
            return self.positions[n], self.positions[n+1] if n+1 < len(self.positions) else len(self.text)

        def relevance(n):
            start, end = bounds(n)
            part = self.text[max(left, start):min(right, end)]
            words = set(re.findall(r"[\w-]+", part.casefold()))
            return bool(anchor and anchor in part), len(words & query_words), len(part)

        best = max(range(first, last+1), key=relevance)
        start, end = bounds(best)
        path = self.starts[best][1]
        # Extend by at most one neighboring child per side, inside this section.
        low = max(start, self.offsets[max(0, index-1)], left-400)
        high = min(end, self.ends[min(len(self.ends)-1, index+1)], right+400)
        if low > start and low < left:
            line = self.text.find("\n", low, left)
            if line >= 0:
                low = line+1
        if high < end and high > right:
            line = self.text.rfind("\n", right, high)
            if line >= 0:
                high = line+1
        first_child = index-1 if low < left else index
        last_child = index+1 if high > right else index
        return path, self.text[low:high], first_child, last_child
