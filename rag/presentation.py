"""Small, question-specific writing policies for both answer engines."""
import re

CORE = ("Answer directly in compact Markdown. State each fact once. Keep qualifications and exceptions. "
        "Skip incomplete passages, dangling introductions and repeated summaries. "
        "Use inline code for identifiers. For contrasting rules use one introductory sentence "
        "and short bullets with bold labels. Never invent details to fill a format.")

STYLES = {
    "comparison": "Give the main difference first. Use a Markdown table for multiple shared criteria, otherwise labeled bullets.",
    "procedure": "Give the goal, then short numbered steps in order. Use a fenced mermaid flowchart only for complex branching workflows.",
    "reason": "Explain the cause and practical effect using concrete evidence.",
    "choice": "Lead with when to use each option. Include supported exceptions.",
    "diagnosis": "Separate likely cause, diagnostic checks and supported fixes.",
    "definition": "Define the concept first. Expand acronyms only if supported. Briefly explain its purpose.",
    "architecture": "Explain component responsibilities and interactions. Use a fenced mermaid diagram if it clarifies the relationships.",
    "fact": "Give a direct answer in one to three sentences.",
}

INTENTS = (
    ("comparison", r"\b(compare|contrast|differences?|versus|vs|both .+ and)\b"),
    ("diagnosis", r"\b(troubleshoot|debug|fix|fails?|failing|exception when)\b"),
    ("architecture", r"\b(architecture|components interact|system design)\b"),
    ("choice", r"\b(when (should|to|do)|which|trade-?offs?|advantages?)\b"),
    ("procedure", r"\b(steps|workflow|process of|how to|how do (i|we)|implement|procedure)\b"),
    ("reason", r"\b(why|what happens|how (does|do|can))\b"),
    ("definition", r"\b(what (is|are)|define|explain|describe)\b"),
)


def intent(query):
    for name, pattern in INTENTS:
        if re.search(pattern, query, re.I):
            return name
    return "fact"


def format_instruction(query):
    if re.search(r"\b(mermaid|flowchart|diagram)\b", query, re.I):
        return ("Use a short fenced ```mermaid block with simple labels and no directives. "
                "Use sequenceDiagram for interactions, flowchart for steps or classDiagram for classes. "
                "Show only supported relationships. Close the fence on its own line.")
    if re.search(r"\b(code (block|example|sample|snippet)|snippet|(?:java|python|sql|javascript) example|"
                 r"(show|write|give|include|provide) (?:[\w+#.-]+ ){0,4}code)\b", query, re.I):
        return ("Use a short fenced code block with a language tag. Preserve indentation. "
                "Explain the key behavior once. Use only supported examples.")
    if re.search(r"\b(in a table|as a table|tabular)\b", query, re.I):
        return "Use a Markdown table with a header and matching columns."
    return ""


def detailed(query):
    return bool(re.search(r"\b(in detail|detailed|in depth|step by step)\b", query, re.I))


def prompt(query, kind=None):
    kind = kind or intent(query)
    style = STYLES[kind]
    if kind == "fact" and (format_instruction(query) or detailed(query)):
        style = ""
    if re.search(r"\b(briefly|concise|in short|one sentence)\b", query, re.I):
        length = "Keep prose to one sentence."
    elif detailed(query):
        length = "Use short sections up to 350 words when useful."
    elif kind in ("procedure", "comparison", "architecture"):
        length = "Aim for under 250 words."
    else:
        length = "Aim for under 100 words."
    return " ".join(filter(None, [CORE, style, format_instruction(query), length]))


def budget(query):
    if detailed(query) or format_instruction(query) or intent(query) in ("architecture", "procedure", "comparison"):
        return 896
    return 512


def contrast(lines):
    """Emphasize existing labels without changing the original citation strings."""
    bullets = []
    for line in lines:
        text = re.sub(r"^[-*] +", "", line.strip())
        text = re.sub(r"^([^*\n:]{1,60}?)(: | (?:is|are|defines?|describes?|stands for|refers? to|guarantees?) )", r"**\1**\2", text, count=1)
        bullets.append("- " + text)
    intro = "The rules depend on what you need to do." if lines[0].startswith(("- ", "* ")) else "Here’s how the two differ."
    return intro + "\n\n" + "\n".join(bullets)


LEAD = re.compile(r"(?:^|(?<=[.!?]) +)(?:here(?: is| are|’s|'s)|see|consider|for example|example|"
                  r"as shown|the following)\b[^.!?\n]{0,90}:\s*$", re.I)


def clean(text):
    """Conservatively edit prose only. Preserve repeated steps, tables and fenced literals."""
    output = []
    fence = None
    seen = set()
    for line in text.strip().splitlines():
        if fence:
            output.append(line)
            if fence.fullmatch(line):
                fence = None
            continue
        start = re.match(r"^\s*(`{3,}|~{3,})", line)
        if start:
            marker = start[1]
            fence = re.compile(r"\s*" + marker[0] + "{%d,}" % len(marker) + r"\s*")
        elif re.match(r"^[\w]", line) and not any(c in line for c in "|`"):
            if line.endswith((".", "!", "?")):
                key = re.sub(r"^(?:in summary|in conclusion|to summarize),? +", "", line, flags=re.I)
                key = key[:1].lower() + key[1:]
                if key in seen:
                    continue
                seen.add(key)
                line = re.sub(r"^(.+[.!?]) +\1$", r"\1", line)
        output.append(line)
    if fence:
        return ""  # Allow the caller's bounded retry to repair an incomplete block.
    while output:
        last = output[-1]
        if last and not last.startswith((" ", "\t", "|")):
            output[-1] = LEAD.sub("", last)
        if output[-1].strip():
            break
        output.pop()
    return "\n".join(output).strip()
