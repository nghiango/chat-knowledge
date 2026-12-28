import unittest
from io import BytesIO

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from parser import parse


class ParserTests(unittest.TestCase):
    def test_overlap(self):
        text = "hello world " * 200 + "end"
        chunks = parse(text.encode(), "txt")
        self.assertEqual([c["index"] for c in chunks], [0, 1, 2])
        self.assertEqual(chunks[0]["text"] + "".join(c["text"][150:] for c in chunks[1:]), text)
        self.assertEqual(len(parse(b"x" * 1000, "txt")), 1)

    def test_markdown(self):
        self.assertEqual(parse("# Café\r\nBody".encode("utf-8-sig"), "md"),
                         [dict(index=0, page=None, text="# Café\nBody")])

    def test_invalid(self):
        for data in (b" ", b"\xff", b"a\x00b"):
            with self.assertRaises(ValueError):
                parse(data, "txt")

    def test_pdf(self):
        writer = PdfWriter()
        writer.add_blank_page(300, 300)
        page = writer.add_blank_page(300, 300)
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                 NameObject("/Subtype"): NameObject("/Type1"),
                                 NameObject("/BaseFont"): NameObject("/Helvetica")})
        page["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F1"): font})
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 20 100 Td (Hello PDF) Tj ET")
        page[NameObject("/Contents")] = stream
        buf = BytesIO()
        writer.write(buf)
        self.assertEqual(parse(buf.getvalue(), "pdf"), [dict(index=0, page=2, text="Hello PDF")])

    def test_paragraph_boundary(self):
        text = "a" * 860 + "\n\n" + "b" * 400
        first, second = parse(text.encode(), "txt")
        self.assertTrue(first["text"].endswith("\n\n"))
        self.assertEqual(first["text"] + second["text"][150:], text)
