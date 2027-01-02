"""Select a verbatim Markdown window without separating a rule from its explanation."""
import re

import markdown_context
import presentation
import ranking


def enabled(question, hit):
    return (hit.get("filename", "").lower().endswith(".md") and not hit.get("structure")
            and not presentation.format_instruction(question) and not ranking.subject(question)
            and not ranking.identifiers(question) and "\n" not in question)


def window(question, text, size=1100):
    if len(text) <= size:
        return text
    terms = {t.removesuffix("s") for t in ranking.terms(question)}
    # Consider starts at paragraph, line and sentence boundaries, with a fallback
    # for a single long line. Never synthesize or reorder source sentences.
    breaks = {0, *(m.end() for m in re.finditer(r"\n+|(?<=[.!?]) +", text))}
    starts = set(breaks)
    starts.update(range(0, len(text), size//2))
    best = None
    for start in sorted(starts):
        end = min(start+size, len(text))
        if end < len(text):
            stop = max(text.rfind("\n", start+size//2, end), text.rfind(". ", start+size//2, end))
            if stop >= 0:
                end = stop+1
        span = text[start:end].strip()
        words = {w.removesuffix("s") for w in re.findall(r"[^\W_]+", ranking.normalize(span))}
        score = (len(terms & words), start in breaks, len(span)//200, -start)
        if best is None or score > best[0]:
            best = score, span
    return best[1]


def instruction(question):
    if re.match(r"^(?:why|how (?:do|does|can)|what happens)\b", question, re.I):
        return " State the mechanism and its consequence together. Include the condition under which it applies."
    return " Include all requested conditions and supported exceptions."


def candidates(question, hits):
    """Collect distinct, finished prose lines with their real source, never model-supplied text."""
    terms = {w.removesuffix("s") for w in ranking.terms(question)}
    found = {}
    for hit in hits:
        if not enabled(question, hit):
            continue
        for line in markdown_context.prose(hit["text"]):
            if not 35 <= len(line) <= 500:
                continue
            words = {w.removesuffix("s") for w in re.findall(r"[^\W_]+", ranking.normalize(line))}
            score = len(terms & words)
            if score:
                found.setdefault(line, (score, hit))
    return [(line, found[line][1]) for line in sorted(found, key=lambda s: -found[s][0])[:12]]
