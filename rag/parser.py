from io import BytesIO

from pypdf import PdfReader

import sections

SIZE = 1000
OVERLAP = 150


def pages(data, kind):
    if kind in ("md", "txt"):
        yield None, data.decode("utf-8-sig")
    elif kind == "pdf":
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise ValueError("Encrypted PDF")
        for number, page in enumerate(reader.pages, 1):
            yield number, page.extract_text()
    else:
        raise ValueError("Unsupported format")


def parse(data, kind):
    chunks = []
    for page, text in pages(data, kind):
        text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
        if "\x00" in text:
            raise ValueError("Binary data")
        if kind == "md":
            for section, part in sections.markdown(text):
                item = dict(index=len(chunks), page=page, text=part, section=section)
                chunks.append(item)
                if len(chunks) > 15000:
                    raise ValueError("Too many chunks")
            continue
        start = 0
        while start < len(text):
            end = start + sections.token_end(text[start:start + SIZE], sections.BUDGET)
            if end < len(text):
                # Prefer paragraph and sentence endings in the last 20%.
                for separator in ("\n\n", "\n", ". ", "? ", "! ", "。", "！", "？", " "):
                    pos = text.rfind(separator, start + 800, end)
                    if pos >= 0:
                        end = pos + len(separator)
                        break
            part = text[start:end]
            if part.strip():
                chunks.append(dict(index=len(chunks), page=page, text=part))
            if len(chunks) > 15000:
                raise ValueError("Too many chunks")
            if end == len(text):
                break
            start = end - OVERLAP
    if not chunks:
        raise ValueError("No readable text")
    return chunks
