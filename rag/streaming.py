"""Read Ollama's NDJSON envelope and expose only the provisional answer field."""
import json
import re


def draft(content):
    match = re.search(r'"answer"\s*:\s*"', content)
    if not match:
        return ""
    tail = content[match.end():]
    try:
        text, _ = json.JSONDecoder().raw_decode('"' + tail)
    except json.JSONDecodeError:
        try:
            text = json.loads('"' + tail + '"')
        except json.JSONDecodeError:
            return ""
    return text


def collect(response, publish):
    content = ""
    last = ""
    for line in response:
        event = json.loads(line)
        content += event["message"]["content"]
        text = draft(content)
        if text and text != last:
            publish(dict(type="draft", text=text))
            last = text
        if event.get("done"):
            return json.loads(content)
    raise IOError("Incomplete model stream")
