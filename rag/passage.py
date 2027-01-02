"""Reorder a bounded set of distinct passages after Markdown expansion."""
import os
import re

import glossary
import ranking
import understanding

ENABLED = os.getenv("PASSAGE_RERANK", "1") == "1"
WINDOW = 5


def tokens(text):
    return re.findall(r"[^\W_]+", ranking.normalize(text))


def answer_support(text, words):
    """Distinguish answered study questions from lists of prompts."""
    prefix = text[:600]
    answer = re.search(r'(?im)^\s*(?:\*{0,2}A:|\?\?\? question "[^"]*answer[^"]*")', prefix)
    if answer and text[answer.end():].strip("* \t\n"):
        prompt = set(tokens(prefix[:answer.start()]))
        return .4 * len(words & prompt) / len(words)
    prompts = re.findall(r"(?m)^\s*[-*] [^\n]+\?\s*$", text)
    return -.6 if len(prompts) >= 3 and not re.search(r"(?im)^\s*\*{0,2}A:", text) else 0.


def order(query, hits):
    if (len(hits) < 2 or "\n" in query or ranking.identifiers(query)
            or hits[0].get("structure")):
        return hits
    topic = ranking.subject(query)
    if (topic and " " not in topic) or ranking.extract(query, hits[0])[0]:
        return hits
    words = set(ranking.terms(query)) - {"difference", "between", "both", "use"}
    if not words:
        return hits
    acronyms = {term.lower() for term in re.findall(r"\b[A-Z]{2,6}\b", query)}
    acronyms.update(words.intersection(understanding.ALIASES))
    sequence = tokens(query)
    pairs = {(a, b) for a, b in zip(sequence, sequence[1:]) if a in words and b in words}

    def priority(rank):
        hit = head[rank]
        text = hit["text"]
        body = tokens(text)
        heading = tokens(hit.get("section", "").split("›")[-1])
        defined = set()
        if acronyms:
            defined = {term.lower() for term, _ in glossary.discover(text)}
            normalized = " " + " ".join(body) + " "
            for term in acronyms.intersection(understanding.ALIASES):
                if " " + understanding.ALIASES[term].lower() + " " in normalized:
                    defined.add(term)
        coverage = len(words.intersection(body) | (words & defined)) / len(words)
        title = len(words.intersection(heading)) / len(words)
        phrases = len(pairs.intersection(zip(body, body[1:]))) / max(1, len(pairs))
        # Use the original order as a prior when passages have similar support.
        value = .65 * coverage + .45 * title + .35 * phrases - .22 * rank
        value += answer_support(text, words)
        if acronyms:
            value += .65 * len(acronyms & defined) / len(acronyms)
        if "scores" in hit:
            hit["scores"].update(passage=value, originalRank=rank+1)
        return value

    head = hits[:WINDOW]
    eligible = [i for i, hit in enumerate(head)
                if hit.get("score") is not None and ranking.evidence(query, hit) in ranking.ACCEPTED]
    if not eligible or eligible[0] != 0:
        return hits
    # Move only the strongest passage. Keep supporting evidence in its prior order.
    winner = max(eligible, key=priority)
    if winner == 0:
        return hits
    ordered = [head[winner]] + [head[i] for i in eligible if i != winner]
    for i, hit in zip(eligible, ordered):
        head[i] = hit
    return head + hits[WINDOW:]
