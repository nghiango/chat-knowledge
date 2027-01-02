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


def check(result, cards, judge, *, single_review=False, batch=None):
    """Judge non-verbatim units using only cited cards. Drop unverified text and unused sources."""
    pieces = units(result["answer"])
    rows = []
    matches = [exact_index(unit, cards) for unit in pieces]
    values = numbers(" ".join(c["text"] for c in cards))
    pending = [i for i, unit in enumerate(pieces) if matches[i] is None and numbers(unit) <= values
               and not (len(pieces) == 1 and single_review)][:8]
    decisions = {}
    for start in range(0, len(pending), 4):
        group = pending[start:start+4]
        if batch and len(group) > 1:
            labels = {f"claim{i+1}": pieces[i] for i in group}
            response = batch(labels, cards)
            if isinstance(response, dict):
                for i, key in zip(group, labels):
                    decisions[i] = response.get(key)
        else:
            for i in group:
                decisions[i] = judge(pieces[i], cards)
    # Small models sometimes reject an entire group. Recheck only the most
    # source-aligned unit, still requiring a valid verdict and final review.
    if (batch and len(pending) > 1 and not any(i is not None for i in matches)
            and all(isinstance(decisions.get(i), dict) and decisions[i].get("supported") is False
                    for i in pending)):
        evidence = set().union(*(set(ranking.terms(c["text"])) for c in cards))
        def overlap(i):
            words = set(ranking.terms(pieces[i]))
            return len(words & evidence) / max(1, len(words))
        grouped = pending[:-1] if len(pending) % 4 == 1 else pending
        best = max(grouped, key=overlap)
        if overlap(best) >= .7:
            decisions[best] = judge(pieces[best], cards)
    for position, unit in enumerate(pieces):
        index = matches[position]
        if index is not None:
            rows.append((unit, [result["sources"][index]], "extract"))
            continue
        if not numbers(unit) <= values:
            continue
        if len(pieces) == 1 and single_review:
            # The existing whole-answer review checks exactly this one unit.
            rows.append((unit, result["sources"], "review"))
            continue
        verdict = decisions.get(position)
        if not isinstance(verdict, dict):
            continue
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


def statements(hit):
    """Compare short declarative prose only. Keep subjects, units and qualifiers intact."""
    if not hit.get("documentId"):
        return
    for unit in units(hit["text"]):
        if len(unit) > 320 or any(mark in unit for mark in ("|", "`", "~~~", "?", "#")):
            continue
        text = plain(unit)
        value = ranking.normalize(text).rstrip(".")
        if len(value.split()) < 3:
            continue
        # Compare one dimension at a time so a changed condition is not a match.
        numeric = re.sub(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])", "<number>", value)
        if numeric.count("<number>") == 1:
            yield ("quantity", numeric), value, text
        if re.search(r"\b(is|are|can|must|will|should|does|do|has|have)\b", value):
            positive = re.sub(r"\b(can)not\b", r"\1", value)
            positive = re.sub(r"\b(is|are|can|must|will|should|does|do|has|have) not ", r"\1 ", positive)
            yield ("polarity", positive), value, text


def conflicts(answer, sources, pool):
    """Flag up to three cross-document differences involving the returned answer."""
    def describe(hit, text):
        return dict(documentId=hit["documentId"], filename=hit.get("filename") or hit["documentId"], text=text)

    anchors = {}
    rendered = ranking.normalize(plain(answer))
    for source in sources:
        for key, value, text in statements(source):
            if value in rendered:
                anchors[key] = (value, describe(source, text))
    if not anchors:
        return []
    pairs = []
    for hit in pool:
        for key, value, text in statements(hit):
            if key not in anchors:
                continue
            original, first = anchors[key]
            if first["documentId"] != hit["documentId"] and value != original:
                pairs.append([first, describe(hit, text)])
                del anchors[key]
                if len(pairs) == 3 or not anchors:
                    return pairs
    return pairs
