from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile
import unittest

from storage import audit, backup, restore


class StorageTests(unittest.TestCase):
    def test_restore_checks_library_and_refuses_overwrite(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "library"
            doc = root / str(uuid4())
            doc.mkdir(parents=True)
            (doc / "name").write_text("notes.txt")
            (doc / "content").write_text("hello")
            data = BytesIO()
            expected = backup(root, data)
            target = Path(tmp) / "restored"
            self.assertEqual(restore(target, data), expected)
            self.assertEqual((target / doc.name / "content").read_text(), "hello")
            with self.assertRaises(ValueError):
                restore(target, data)
            (doc / "chunks.json").write_text("[]")
            with self.assertRaises(ValueError):
                audit(root)

    def test_rejects_escaping_path(self):
        with TemporaryDirectory() as tmp:
            data = BytesIO()
            with ZipFile(data, "w") as archive:
                archive.writestr("format", "chat-knowledge-1")
                archive.writestr("../unexpected", "bad")
            with self.assertRaises(ValueError):
                restore(Path(tmp) / "new", data)
            self.assertFalse((Path(tmp) / "new").exists())
