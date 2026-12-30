"""Compact reference labels for saved chats. Never supply a saved answer as evidence."""
import re

import ranking
import understanding as u

RETURN = re.compile(r"^(?:go back to|back to|return to|revisit|regarding) (.+?)(?:[,;:]\s*|\s+[-–—]\s+)(.+)$", re.I)
CODE = re.compile(r"^(?:explain|describe|walk me through|how does) (?:the |that |this |your )?(?:previous |last )?(?:code(?: block)?|snippet|example)(?: work)?[?.!]*$", re.I)
CUE = re.compile(r"^(?:why(?=[?.!]*$)|how so|elaborate|what about (?:performance|security|scalability|benefits|use cases)|and (?:its )?limitations|¿?y|por qué|et|pourquoi|dime más|explique davantage)\b|^(それ|その|では|なぜ|もっと詳しく|它|那麼|那么|为什么)", re.I)


def resolve(query, history):
    entries = history
    back = RETURN.fullmatch(query)
    if back:
        name, query = back.groups()
        entries = [e for e in entries if re.search(r'(?<!\w)' + re.escape(name.strip()) + r'(?!\w)', e['topic'], re.I)]
        if not entries:
            return query, None, None, u.clarify("Which earlier topic do you mean? Please restate the question.")
    if u.ORDINAL.search(query):
        entries = [e for e in entries if e['items']]
    if CODE.fullmatch(query):
        code = next((e for e in reversed(entries) if e['code']), None)
        if not code:
            return query, None, None, u.clarify("Which code example do you mean? Please name its topic.")
        topic = code['topic']
        question = f"How does the {code['code']} code example for {topic} work?"
        return question, topic + " " + code['code'], topic, None
    latest = entries[-1] if entries else None
    context = [dict(query=latest['topic'], answer='\n'.join('- ' + s for s in latest['items']))] if latest else []
    result = u.resolve(query, context)
    if result[1] or result[3]:
        return result
    if back or (not ranking.identifiers(query) and (CUE.search(query) or
            re.search(r'\b(it|its|they|their|them|that|those|these|this|former|latter|above)\b', query, re.I))):
        if latest:
            topic = latest['topic']
            question = query.rstrip('?.!') + ' about ' + topic
            return question, topic + ' ' + query, topic, None
    return result


def snapshot(query, history, answer):
    if history and 'topic' in history[-1]:
        topic = resolve(query, history)[2]
    else:
        topic = u.resolve(query, history)[2]
    topic = (topic or u.focus(query))[:140]
    code = re.search(r'(?ms)^(?:```|~~~)([\w+#.-]*)[^\n]*\n(.+?)^(?:```|~~~)', answer)
    label = ''
    if code:
        identifiers = re.findall(r'\b[A-Za-z_]\w*(?=\()', code[2])
        label = ' '.join([code[1] or 'source', *dict.fromkeys(identifiers)])[:80]
    entities = re.findall(r'\b(?:Spring Boot|[A-Z][\w.+#-]*|java|python|redis|kafka|sql|javascript)\b',
                          topic + ' ' + label)
    intent = "Explanation"
    for pattern, name in [(r"\b(compare|vs|versus|difference)\b", "Comparison"),
                          (r"\b(implement|implementation|example|code|snippet)\b", "Implementation"),
                          (r"\b(list|use cases|features)\b", "Overview"),
                          (r"\b(limitations|disadvantages|drawbacks)\b", "Limitations"),
                          (r"^(what is|define) ", "Definition")]:
        if re.search(pattern, query, re.I):
            intent = name
            break
    return dict(topic=topic, intent=intent, entities=list(dict.fromkeys(entities))[:8],
                items=u.items(answer)[:20], code=label)
