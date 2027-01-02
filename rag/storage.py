"""Offline library checks and backup. Run only with all writers stopped."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import uuid
import zipfile
from contextlib import closing

import sqlite_vec
import runtime


def require(ok, message):
    if not ok:
        raise ValueError(message)


def audit(root):
    require(root.is_dir() and not root.is_symlink(), "Expected a library directory")
    for path in root.rglob("*"):
        require(not path.is_symlink(), f"Unexpected symlink: {path}")
    docs = {}
    for folder in root.iterdir():
        if not folder.is_dir() or folder.name == "chats":
            continue
        require(str(uuid.UUID(folder.name)) == folder.name, "Unexpected directory")
        require((folder / "name").read_text().strip() and (folder / "content").stat().st_size,
                f"Incomplete document {folder.name}")
        source = folder / "chunks.json"
        if source.exists():
            data = source.read_bytes()
            chunks = json.loads(data)
            require(isinstance(chunks, list) and chunks and all(
                chunk["index"] == i and isinstance(chunk["text"], str)
                for i, chunk in enumerate(chunks)), "Invalid chunk metadata")
            docs[folder.name] = (hashlib.sha256(data).hexdigest(), len(chunks))
        else:
            docs[folder.name] = None
    chats = list((root / "chats").glob("*.json"))
    for path in chats:
        chat = json.loads(path.read_bytes())
        require(chat["summary"]["id"] == path.stem and isinstance(chat["turns"], list),
                f"Invalid chat {path.name}")
    journal = root / "jobs.json"
    if journal.exists():
        jobs = json.loads(journal.read_bytes())
        require(isinstance(jobs, dict) and all(str(uuid.UUID(k)) == k and v in
                ("queued", "processing", "indexing", "rebuild", "rebuild-processing", "rebuild-indexing", "done", "failed") for k, v in jobs.items()),
                "Invalid job journal")
    stale = []
    for _, name in runtime.MODELS.values():
        path = root / name
        if not path.exists():
            continue
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.enable_load_extension(True)
            sqlite_vec.load(db)
            db.enable_load_extension(False)
            require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], name)
            for doc, rev, count in db.execute(
                    "SELECT document_id,revision,count(*) FROM vectors GROUP BY document_id,revision"):
                require(doc in docs, f"Orphan vectors in {name}: {doc}")
                if docs[doc] != (rev, count):
                    stale.append([name, doc])
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='passages'").fetchone():
                for left, right in (("vectors", "passages"), ("passages", "vectors")):
                    require(not db.execute(f"SELECT rowid FROM {left} EXCEPT SELECT rowid FROM {right} LIMIT 1")
                            .fetchone(), f"Keyword index mismatch: {name}")
    return dict(documents=len(docs), chats=len(chats), staleIndexes=stale)


def backup(root, output):
    report = audit(root)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("format", "chat-knowledge-1")
        for path in root.rglob("*"):
            if path.is_file():
                archive.write(path, path.relative_to(root).as_posix())
    return report


def restore(root, source):
    require(not root.exists() and not root.is_symlink(), "Restore requires a new directory")
    root.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root.parent) as temp:
        stage = Path(temp) / "library"
        stage.mkdir()
        with zipfile.ZipFile(source) as archive:
            require(archive.read("format") == b"chat-knowledge-1", "Unknown backup format")
            for entry in archive.infolist():
                if entry.filename == "format":
                    continue
                relative = Path(entry.filename)
                require(not relative.is_absolute() and ".." not in relative.parts, "Unsafe archive path")
                target = stage / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as incoming, target.open("xb") as output:
                    shutil.copyfileobj(incoming, output)
        report = audit(stage)
        stage.rename(root)
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["audit", "backup", "restore"])
    parser.add_argument("--root", type=Path, default=Path(os.getenv("DOCUMENTS_DIR",
                                                                    Path.home()/".chat-knowledge/documents")))
    args = parser.parse_args()
    if args.command == "backup":
        require(not sys.stdout.isatty(), "Redirect backup output to a ZIP file")
        result = backup(args.root, sys.stdout.buffer)
    elif args.command == "restore":
        args.root.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=args.root.parent) as stream:
            shutil.copyfileobj(sys.stdin.buffer, stream)
            stream.seek(0)
            result = restore(args.root, stream)
    else:
        result = audit(args.root)
    print(json.dumps(result), file=sys.stderr)
