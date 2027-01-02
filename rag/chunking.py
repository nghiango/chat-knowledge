"""Topic-sensitive cuts and bounded source spans. No inference or generated annotations."""
import re
from bisect import bisect_right

import hierarchy
import sections

STOP = set("the and this that with for from into are can when use using then you will have".split())
BREAK = re.compile(r"\n\n+|\n|(?<=[.!?]) +|[。！？]")
PARENT = 3000


def words(text):
    return set(re.findall(r"\w{3,}", text.casefold())) - STOP


def cut(text, start, end, stop):
    """Prefer a change in vocabulary over breaking a paragraph's train of thought."""
    lower = start + (end-start)//2
    options = list(BREAK.finditer(text, lower, end))

    def score(match):
        pos = match.end()
        before = words(text[max(start, pos-200):pos])
        after = words(text[pos:min(stop, pos+200)])
        gap = 0
        if len(before) >= 2 and len(after) >= 2:
            gap = 1 - len(before & after) / min(len(before), len(after))
        boundary = 1 if match[0].startswith("\n\n") else .45 if match[0] == "\n" else 0
        return boundary + gap + (pos-start)/(end-start)
    if options:
        # Limit work on dense, punctuation-heavy input.
        return max(options[-48:], key=score).end()
    pos = text.rfind(" ", lower, end)
    return pos + 1 if pos >= lower else end


def protected(text, fences):
    """Locate tables and fenced examples once, including a nearby caption when it fits."""
    lines = text.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    blocks = []
    i = f = 0
    while i < len(lines):
        header = ""
        if f < len(fences) and fences[f][0] == offsets[i]:
            end = fences[f][1]
            f += 1
            j = bisect_right(offsets, end)-1
        else:
            j = hierarchy.table(lines, i)
            if not j:
                i += 1
                continue
            end = offsets[j]
            header = lines[i].strip()[:160]
        start = offsets[i]
        prev = i-1
        if prev >= 0 and not lines[prev].strip():
            prev -= 1
        if prev >= 0 and lines[prev].rstrip().endswith(":") and len(lines[prev]) <= 220:
            earlier = offsets[prev]
            if end-earlier <= 2400 and sections.token_end(text[earlier:end], 640) == end-earlier:
                start = earlier
        blocks.append((start, end, header))
        i = j
    return blocks


def markdown(text):
    starts, fences = sections.boundaries(text)
    blocks = protected(text, fences)
    starts.append((len(text), ""))
    block = index = 0
    for (start, path), (stop, _) in zip(starts, starts[1:]):
        group = []
        size = 0
        intro = ""
        while start < stop:
            while block < len(blocks) and blocks[block][1] <= start:
                block += 1
            window = text[start:min(start + 1600, stop)]
            end = start + sections.token_end(window, sections.BUDGET)
            if end < stop:
                end = cut(text, start, min(start + sections.SIZE, end), stop)
            hint = intro
            for k in range(block, len(blocks)):
                left, right, header = blocks[k]
                if left >= end:
                    break
                if left < start and header:
                    hint = header
                if right > end:
                    if left > start:
                        end = left
                    elif right <= stop and right-start <= 2400 and sections.token_end(text[start:right], 640) == right-start:
                        end = right
                    else:
                        # An oversized block must split. Prefer complete rows or code lines.
                        pos = text.rfind("\n", start, end)
                        if pos > start and text[start:pos].strip():
                            end = pos+1
                    break
            part = text[start:end]
            start = end
            if not part.strip():
                if group:
                    group[-1]["text"] += part
                    size += len(part)
                continue
            if group and size + len(part) > PARENT:
                yield from parent(group)
                group, size = [], 0
            item = dict(index=index, page=None, section=path, text=part)
            if hint and hint not in part:
                item["context"] = hint
            if not group:
                first = next((line.strip() for line in part.splitlines()
                              if line.strip() and not line.lstrip().startswith("#")), "")
                intro = (first if 20 <= len(first) <= 160 and first[0].isalnum()
                         and first.endswith((".", ":", "?")) else "")
            group.append(item)
            index += 1
            size += len(part)
        yield from parent(group)


def parent(group):
    for item in group:
        if len(group) > 1:
            item.update(parentStart=group[0]["index"], parentEnd=group[-1]["index"])
        yield item
