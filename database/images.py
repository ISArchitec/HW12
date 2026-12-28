from pathlib import Path

from database import _connection


_media_types = {
    ".svg": "image/svg+xml", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".png": "image/png", ".webp": "image/webp",
}


def initialize(directory: Path | None) -> None:
    with _connection() as db:
        if not db.in_transaction:
            db.execute("BEGIN IMMEDIATE")
        db.execute("""
            CREATE TABLE IF NOT EXISTS images (
                filename TEXT PRIMARY KEY NOT NULL,
                media_type TEXT NOT NULL,
                content BLOB NOT NULL
            )
        """)
        if directory is None:
            return
        for path in directory.glob("*"):
            media_type = _media_types.get(path.suffix.lower())
            if not media_type or path.is_symlink() or not path.is_file():
                continue
            if db.execute("SELECT 1 FROM images WHERE filename = ?", (path.name,)).fetchone():
                continue
            db.execute(
                "INSERT INTO images (filename, media_type, content) VALUES (?, ?, ?)",
                (path.name, media_type, path.read_bytes()),
            )


def get_image(filename: str) -> tuple[str, bytes]:
    with _connection() as db:
        row = db.execute("SELECT media_type, content FROM images WHERE filename = ?", (filename,)).fetchone()
    if row is None:
        raise KeyError(filename)
    return row
