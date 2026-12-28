from io import BytesIO

from pypdf import PdfReader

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
        for start in range(0, len(text), SIZE - OVERLAP):
            part = text[start:start + SIZE]
            if part.strip():
                chunks.append(dict(index=len(chunks), page=page, text=part))
            if len(chunks) > 15000:
                raise ValueError("Too many chunks")
            if start + SIZE >= len(text):
                break
    if not chunks:
        raise ValueError("No readable text")
    return chunks
