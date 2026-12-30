"""Resolve conversational references and produce bounded, source-scoped search hints."""
import re

import ranking

ALIASES = {
    "jmm": "Java Memory Model", "jvm": "Java Virtual Machine",
    "jdk": "Java Development Kit", "jre": "Java Runtime Environment",
    "pecs": "Producer Extends Consumer Super", "gc": "garbage collection",
    "ttl": "time to live", "di": "dependency injection", "ioc": "inversion of control",
}
ORDINALS = "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth".split()
ORDINAL = re.compile(r"\b(?:the )?(" + "|".join(ORDINALS) +
                     r"|\d{1,3}(?:st|nd|rd|th)) (?:one|item|option|example|use case|row|point)\b", re.I)
PAIR = re.compile(r"(?:(?:what is the difference between|compare) ([\w.+#-]+) (?:and|with|to) "
                  r"([\w.+#-]+)(?: in [\w.-]+)?|([\w.+#-]+) (?:vs\.?|versus) ([\w.+#-]+))[?]?", re.I)
EXAMPLE = re.compile(r"^(?:please )?(?:give|show|provide|write)(?: me)? (?:an? )?"
                     r"(?:(?:java|spring boot|python|sql|javascript|code|working|simple) )*"
                     r"(?:example|code|snippet)(?: for (?:it|that|the previous explanation))?[?.!]*$", re.I)


def pair(query):
    match = PAIR.fullmatch(query.strip())
    if match:
        return tuple(term for term in match.groups() if term)


def clarify(message):
    return dict(status="clarification_needed", answer=message, sources=[])


def items(text):
    """Only top-level list entries and table keys can be referenced by position."""
    result = []
    fence = None
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
        elif not fence:
            match = re.match(r"^(?:[-*+] |\d+[.)] )(.+)", line)
            if match:
                result.append(match[1])
    if not result:
        rows = [line.strip().strip("|").split("|")[0] for line in text.splitlines() if "|" in line]
        if len(rows) > 2 and re.fullmatch(r"\s*:?-+:?\s*", rows[1]):
            result = rows[2:]
    return [re.sub(r"[*`]", "", value).strip()[:160] for value in result]


def focus(query):
    value = re.sub(r"^(?:what (?:is|are)|explain|define|tell me about|list) (?:the )?", "", query, flags=re.I)
    return re.sub(r"\s+use cases[?.]*$", "", value, flags=re.I).strip(" ?.")[:140]


def resolve(query, history):
    """Return a standalone question, a search hint, the topic and any clarification."""
    ordinal = ORDINAL.search(query)
    previous = history[-1] if history else {}
    last = previous.get("query", "")
    if ordinal and re.fullmatch(r"(?:explain|describe|expand on|tell me more about|what about|what is)?\s*"
                                r"(?:the )?[\w]+ (?:one|item|option|example|use case|row|point)"
                                r"(?: in (?:more )?detail)?[?.!]*", query, re.I):
        token = ordinal[1].lower()
        number = ORDINALS.index(token)+1 if token in ORDINALS else int(re.match(r"\d+", token)[0])
        entries = items(previous.get("answer", ""))
        if not 1 <= number <= len(entries):
            return query, None, None, clarify("Which item do you mean? Please name it or paste the relevant list.")
        topic = (focus(last) + " " + entries[number-1]).strip()
        return "Explain " + topic, topic, topic, None
    example = EXAMPLE.fullmatch(query)
    reference = re.fullmatch(r"(?:what about (?:its |the )?(?:disadvantages|advantages|drawbacks|limitations)"
                             r"|when should i use it|how does it work|what are its (?:advantages|disadvantages)"
                             r"|explain it|tell me more)[?.!]*", query, re.I)
    if example or reference:
        if not last:
            return query, None, None, clarify("Which concept or technology should I use for this question?")
        if pair(last):
            return query, None, None, clarify("Which of the two topics do you mean? Please name one or ask about both.")
        topic = focus(last)
        if len(history) >= 2:
            _, _, earlier, _ = resolve(last, history[:-1])
            topic = earlier or topic
        if not topic:
            return query, None, None, clarify("Which topic should I explain?")
        question = re.sub(r"\bits\b", lambda _: topic + "’s", query, flags=re.I)
        question = re.sub(r"\bit\b", lambda _: topic, question, flags=re.I)
        if question == query:
            question = query.rstrip("?.!") + " about " + topic
        keywords = re.sub(r"^(?:give|show|provide|write)(?: me)? (?:an? )?", "", query, flags=re.I)
        return question, topic + " " + keywords, topic, None
    return query, None, None, None


def expand(query):
    terms = ranking.terms(query)
    if not 2 <= len(terms) <= 4 or not re.fullmatch(r"[\w.+# -]+[?]?", query):
        return query
    extra = [ALIASES[t] for t in terms if t in ALIASES and ALIASES[t].lower() not in query.lower()]
    return " ".join([query] + extra[:2])


def parts(query):
    pieces = re.split(r"\?\s+(?:and )?|\s+and\s+(?=(?:what|why|when|how|which|where|explain|describe)\b)",
                      query.strip().rstrip("?"), flags=re.I)
    return pieces if 2 <= len(pieces) <= 3 and all(ranking.terms(p) for p in pieces) else []


def coverage(query, hits):
    """Fraction of significant query terms present in eligible passages."""
    terms = set(ranking.terms(query)) - {"explain", "compare", "describe", "give", "show", "me", "please"}
    if not terms or not hits:
        return 0
    words = set()
    for hit in hits:
        words.update(re.findall(r"[\w]+", (hit.get("section", "") + " " + hit["text"]).casefold()))
    return len(terms & words) / len(terms)


def matches_focus(topic, query, hit):
    """Do not let planner rewrites silently change the subject of a follow-up."""
    text = hit.get("section", "") + " " + hit["text"]
    tokens = set(re.findall(r"[\w]+", text.casefold()))
    required = set(ranking.terms(topic))
    if required and len(required & tokens) < max(1, len(required) * .6):
        return False
    if re.search(r"\b(?:disadvantages|drawbacks|limitations)\b", query, re.I):
        return bool(re.search(r"\b(?:disadvantages?|drawbacks?|limitations?|downsides?|trade[ -]?offs?|"
                              r"pitfalls?|risks?|cannot|can't|unable)\b", hit["text"], re.I))
    return True


def code_excerpt(query, topic, hits):
    """Only take complete examples below an explicit matching topic heading."""
    language = re.search(r"\b(java|python|javascript|sql)\b", query, re.I)
    if not language or not re.search(r"\b(?:code|example|snippet)\b", query, re.I):
        return None
    fence = re.compile(r"(?im)^```" + language[1] + r"[ \t]*\n[\s\S]{1,2400}?^```[ \t]*$")
    for hit in hits:
        heading = hit.get("section", "").split(" › ")[-1]
        if not heading or not set(ranking.terms(topic)) <= set(ranking.terms(heading)):
            continue
        for match in fence.finditer(hit["text"]):
            prefix = hit["text"][:match.start()]
            headings = re.findall(r"(?m)^#{1,6} +(.+)$", prefix)
            if headings and headings[-1].strip() != heading:
                continue
            if re.search(r"(?i)\b(?:example|usage)\b", prefix[-100:]):
                return match[0], hit
