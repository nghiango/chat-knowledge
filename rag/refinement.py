"""Select complementary Markdown evidence without generating new factual details."""
import re
from time import monotonic
from urllib.error import URLError

import agent
import answers
import claims
import focus
import grounding
import markdown_context
import presentation
import ranking

# A repeated technical subject links the state change to a separate action.
CHANGE = re.compile(r"\b(?:writ(?:e|es|ten)|sav(?:e|es|ed)|persist(?:s|ed)?|stor(?:e|es|ed)|"
                    r"record(?:s|ed)?|commit(?:s|ted)?|enqueu(?:e|es|ed)|insert(?:s|ed)?)\b", re.I)
ACTION = re.compile(r"\b(?:publish(?:es|ed)?|deliver(?:s|ed)?|send(?:s)?|dispatch(?:es|ed)?|"
                    r"forward(?:s|ed)?|process(?:es|ed)?|consume(?:s|d)?|replay(?:s|ed)?)\b", re.I)
SEQUENCE = re.compile(r"\b(?:then|later|afterwards|subsequently|asynchronous(?:ly)?|background|"
                      r"separate|worker|relay|poller|scheduler|consumer)\b", re.I)
GENERIC = set("system operation process message event method data request application service "
              "problem pattern solution manage address prevent avoid handle work happen help solve".split())
RULE = re.compile(r"(?:`?(?P<label>[A-Z][A-Z0-9_-]*)`?\s*:\s*)?(?:[Ee]nsures? )?"
                  r"[Tt]he (?P<noun>[a-z]+) is (?P<verb>written|created|inserted|added|stored) "
                  r"only if it does not (?:already )?exist(?: \(mutual exclusion\))?\.")


def conditional(query, pool):
    """Make the negative case of an explicit only-if rule clear. Preserve its subject."""
    match = re.search(r"\b(?:when|if) (?:the |a )?(\w+) (?:already )?exists\??$", query, re.I)
    if not match:
        return
    noun = match[1].lower()
    for hit in pool:
        for line in markdown_context.prose(hit["text"]):
            rule = RULE.fullmatch(line)
            if not rule or rule["noun"] != noun:
                continue
            label, verb = rule["label"], rule["verb"]
            if not label or not re.search(r"(?<!\w)" + re.escape(label) + r"(?!\w)", query):
                continue
            explanation = (f"With `{label}`, the {noun} is {verb} only if it does not already exist, "
                           f"so an existing {noun} remains unchanged.")
            yield explanation, [(line, hit)]


def linked(query, pool):
    """Find a pair of complete, source-backed steps sharing a specific query term."""
    if not re.match(r"^(?:why|how (?:do|does|can))\b", query, re.I):
        return
    terms = agent.concepts(query) - GENERIC
    changes, actions = [], []
    for hit in pool:
        for line in markdown_context.prose(hit["text"]):
            if not 35 <= len(line) <= 360 or not line.endswith("."):
                continue
            if re.match(r"(?i)^(explain|describe|discuss|review|show)\b", line):
                continue
            common = {w for w in terms & agent.concepts(line) if len(w) >= 4}
            if not common:
                continue
            if ACTION.search(line) and SEQUENCE.search(line):
                actions.append((line, hit, common))
            elif CHANGE.search(line):
                changes.append((line, hit, common))
    contexts = {id(h): agent.concepts(" ".join(h.get(field, "") for field in
                                              ("relativeFolder", "section", "text"))) for h in pool}
    pairs = []
    for first, h, a in changes[:16]:
        for second, k, b in actions[:16]:
            if not a & b or len(a | b) < 2:
                continue
            if h.get("documentId") != k.get("documentId"):
                # Do not splice similar terminology from two unrelated topics.
                if not (contexts[id(h)] & contexts[id(k)] & terms) - (a & b):
                    continue
            score = (h == k, len(a | b), -len(first)-len(second))
            pairs.append((score, [(first, h), (second, k)]))
    if pairs:
        chosen = max(pairs, key=lambda pair: pair[0])[1]
        yield "\n\n".join(line for line, _ in chosen), chosen


def refine(query, draft, trace, deadline, publish=None):
    if (draft.get("status") != "answered" or presentation.detailed(query) or presentation.format_instruction(query)
            or (draft.get("verification") or {}).get("partial") or deadline-monotonic() < 10):
        return None
    pool = [h for h in trace.pool if focus.enabled(query, h)]
    if not pool:
        return None
    option = next(conditional(query, pool), None)
    if not option:
        option = next(linked(query, pool), None)
    if not option:
        return None
    text, evidence = option
    previous = draft["answer"]
    if claims.plain(text) == claims.plain(previous):
        return None
    if len(evidence) == 2 and ACTION.search(previous) and SEQUENCE.search(previous) and len(previous) <= len(text):
        return None
    trace.phase("refine")
    trace.observe("linked_steps" if len(evidence) == 2 else "condition_check", [dict(text=l) for l, _ in evidence])
    if publish:
        publish(dict(type="routing", route="refined"))
    sources = [hit for _, hit in evidence]
    checked = answers.verify(dict(supported=True, answer=text, quotes=[line for line, _ in evidence]), sources)
    if not checked or claims.conflicts(text, sources, trace.pool):
        return None
    try:
        verdict = agent.decide(
            "Check the proposed explanation using only the numbered evidence. Does every statement follow "
            "from it, preserving all conditions and negations? Does it answer the original question completely? "
            "For a process require connected steps. For a condition require the effect in the requested case. "
            "Reject unrelated examples and contradictory details.",
            dict(question=query, proposed=text, evidence=[dict(id=i, text=l) for i,(l,_) in enumerate(evidence,1)]),
            dict(supported=agent.FLAG, complete=agent.FLAG), min(deadline, monotonic()+18))
    except (URLError, TimeoutError, ValueError, KeyError, TypeError):
        trace.observe("refine_unavailable")
        return None
    if verdict.get("supported") is not True or verdict.get("complete") is not True:
        trace.observe("refine_rejected")
        return None
    rows = ([(line, [source], "extract") for line, source in evidence] if len(evidence) == 2
            else [(text, sources, "review")])
    result = grounding.validate(query, claims.mapped(checked, rows))
    if result:
        trace.observe("refine_verified", result["sources"])
    return result
