import os
import sqlite3
from contextlib import closing
from pathlib import Path

import numpy as np

from embedding.ollama import MODEL, embed
from processing.extract import Skip, extract


def connect():
    path = Path(os.getenv("INDEX_DB", "data/index.sqlite"))
    path.parent.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(path, timeout=30)
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS files(
        doc_id TEXT PRIMARY KEY, file_name TEXT, path TEXT, source TEXT, version TEXT, status TEXT);
    CREATE TABLE IF NOT EXISTS chunks(
        doc_id TEXT REFERENCES files ON DELETE CASCADE, location TEXT, chunk_text TEXT, embedding BLOB);
    CREATE INDEX IF NOT EXISTS by_doc ON chunks(doc_id);
    """)
    return db


def sync(connector):
    files = list(connector.files())
    with closing(connect()) as db:
        old = dict(db.execute("SELECT doc_id,version FROM files"))
        removed = old.keys() - {f.id for f in files}
        changes, pending, skipped = [], [], {}
        count = 0
        for f in files:
            version = f"{connector.source}:{MODEL}:1:{f.kind}:{f.version}"
            if old.get(f.id) == version:
                continue
            status = "indexed"
            try:
                if not f.kind:
                    raise Skip("unsupported")
                parts = extract(f.kind, connector.read(f))
                pending.extend((f.id, loc, text) for loc, text in parts)
                count += 1
            except Skip as exc:
                status = str(exc)
                skipped[f.path] = status
            changes.append((f.id, f.name, f.path, connector.source, version, status))

        vectors = embed([text for _, _, text in pending])
        # Publish all edits and removals together only after every external call succeeded.
        with db:
            db.executemany(
                "DELETE FROM files WHERE doc_id=?", [(key,) for key in removed]
            )
            db.executemany("INSERT OR REPLACE INTO files VALUES(?,?,?,?,?,?)", changes)
            db.executemany(
                "UPDATE files SET file_name=?,path=? WHERE doc_id=?",
                [(f.name, f.path, f.id) for f in files],
            )
            db.executemany(
                "INSERT INTO chunks VALUES(?,?,?,?)",
                [
                    (fid, loc, text, vector.tobytes())
                    for (fid, loc, text), vector in zip(pending, vectors, strict=True)
                ],
            )
        return {
            "indexed": count,
            "skipped": skipped,
            "removed": len(removed),
            "reused": len(files) - len(changes),
            "chunks": db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0],
        }


def load(file_name=None):
    with closing(connect()) as db:
        db.row_factory = sqlite3.Row
        sql = "SELECT * FROM files JOIN chunks USING(doc_id)"
        rows = (
            db.execute(sql + " WHERE file_name=?", (file_name,))
            if file_name
            else db.execute(sql)
        )
        for row in rows:
            item = dict(row)
            vector = np.frombuffer(item.pop("embedding"), dtype="float32")
            yield item, vector
