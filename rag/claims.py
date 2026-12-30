"""Claim-to-source mappings use positions in the final response, never model document IDs."""
import re

import ranking


def units(text):
    """Keep Markdown structures intact. Split ordinary prose at sentence boundaries."""
    result = []
    fence = None
    block = []
    for line in text.splitlines():
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if fence or marker:
            block.append(line)
            if not fence:
                fence = marker[1]
            elif line.strip() == fence:
                result.append("\n".join(block))
                block, fence = [], None
        elif "|" in line:
            if result and "|" in result[-1] and not result[-1].startswith(("```", "~~~")):
                result[-1] += "\n" + line
            else:
                result.append(line)
        elif line.strip():
            if re.match(r"^\s*(?:[-*+] |\d+[.)] |#)", line) or "`" in line:
                result.append(line)
            else:
                result.extend(re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", line.strip()))
    if block:
        result.append("\n".join(block))
    return result


def numbers(text):
    return set(re.findall(r"\d+(?:[.,:]\d+)*", ranking.normalize(text)))


def plain(text):
    return " ".join(re.sub(r"^\s*[-*+] ", "", text).replace("**", "").split())


def exact_index(unit, cards):
    value = plain(unit)
    if not value:
        return None
    # Avoid matching a positive statement inside a negated or qualified sentence.
    end = r"(?=$|\s)" if value.endswith((".", "!", "?")) else r"(?=$|[.!?]$)"
    pattern = re.compile(r"(?:^|[.!?]\s+)" + re.escape(value) + end)
    for i, card in enumerate(cards):
        if any(pattern.search(plain(line)) for line in card["text"].splitlines()):
            return i


def mapped(result, rows, removed=0, missing=()):
    sources, checks = [], []
    for text, hits, method in rows:
        ids = []
        for hit in hits:
            if hit not in sources:
                sources.append(hit)
            ids.append(sources.index(hit) + 1)
        checks.append(dict(text=text, citations=ids, method=method))
    if not checks:
        return None
    return dict(result, sources=sources, verification=dict(
        claims=checks, removed=removed, missing=list(missing), partial=bool(removed or missing)))


def extracted(result):
    """Direct answers have already passed verbatim quote checks in answers.verify."""
    rows = []
    for unit in units(result["answer"]):
        if unit in ("Here’s how the two differ.", "The rules depend on what you need to do.",
                    "Examples from your documents", "Example from your documents") or unit.startswith("*Page "):
            continue
        matches = [h for h in result["sources"] if plain(unit) in plain(h["text"])]
        rows.append((unit, matches[:1] or result["sources"], "extract"))
    return mapped(result, rows or [(result["answer"], result["sources"], "extract")])


def combine(results, missing):
    combined = dict(status="answered", answer="\n\n".join(r["answer"] for r in results))
    rows = []
    for result in results:
        checked = extracted(result)
        sources = checked["sources"]
        for claim in checked["verification"]["claims"]:
            rows.append((claim["text"], [sources[i-1] for i in claim["citations"]], "extract"))
    return mapped(combined, rows, missing=missing)


def check(result, cards, judge, *, single_review=False):
    """Judge non-verbatim units using only cited cards. Drop unverified text and unused sources."""
    pieces = units(result["answer"])
    rows = []
    checks = 0
    for unit in pieces:
        index = exact_index(unit, cards)
        if index is not None:
            rows.append((unit, [result["sources"][index]], "extract"))
            continue
        if not numbers(unit) <= numbers(" ".join(c["text"] for c in cards)):
            continue
        if len(pieces) == 1 and single_review:
            # The existing whole-answer review checks exactly this one unit.
            rows.append((unit, result["sources"], "review"))
            continue
        if checks >= 8:
            continue
        checks += 1
        verdict = judge(unit, cards)
        ids = verdict.get("citations")
        if (verdict.get("supported") is not True or not isinstance(ids, list) or not ids
                or any(type(i) is not int or not 1 <= i <= len(cards) for i in ids)):
            continue
        indexes = [i-1 for i in dict.fromkeys(ids)]
        if numbers(unit) <= numbers(" ".join(cards[i]["text"] for i in indexes)):
            rows.append((unit, [result["sources"][i] for i in indexes], "review"))
    removed = len(pieces) - len(rows)
    if removed:
        result = dict(result, answer="\n\n".join(row[0] for row in rows))
    return mapped(result, rows, removed)
