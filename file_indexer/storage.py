"""SQLite persistence for indexed file metadata."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Iterable

from .models import FileMetadata, SearchCriteria


class FileIndex:
    """Stores and searches file metadata in a local SQLite database."""

    VALID_SORTS = {"name": "name", "size": "size", "date": "modified_at"}

    def __init__(self, database_path: str | Path = "file_index.sqlite3") -> None:
        self.database_path = Path(database_path)
        self.connection = sqlite3.connect(self.database_path)
        self.connection.row_factory = sqlite3.Row
        self.initialize()

    def initialize(self) -> None:
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS files (
                path TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                extension TEXT NOT NULL,
                size INTEGER NOT NULL,
                modified_at REAL NOT NULL,
                indexed_at REAL NOT NULL
            )
            """
        )
        self.connection.execute("CREATE INDEX IF NOT EXISTS idx_files_name ON files(name)")
        self.connection.execute("CREATE INDEX IF NOT EXISTS idx_files_ext ON files(extension)")
        self.connection.execute("CREATE INDEX IF NOT EXISTS idx_files_size ON files(size)")
        self.connection.execute("CREATE INDEX IF NOT EXISTS idx_files_modified ON files(modified_at)")
        self.connection.commit()

    def replace_all(self, files: Iterable[FileMetadata]) -> int:
        records = [
            (file.path, file.name, file.extension, file.size, file.modified_at, file.indexed_at)
            for file in files
        ]
        with self.connection:
            self.connection.execute("DELETE FROM files")
            self.connection.executemany(
                """
                INSERT OR REPLACE INTO files
                    (path, name, extension, size, modified_at, indexed_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                records,
            )
        return len(records)

    def search(self, criteria: SearchCriteria) -> list[FileMetadata]:
        query = "SELECT * FROM files"
        clauses: list[str] = []
        params: list[object] = []

        if criteria.name:
            clauses.append("LOWER(name) LIKE ?")
            params.append(f"%{criteria.name.lower()}%")
        if criteria.extension:
            extension = criteria.extension.lower().lstrip(".")
            clauses.append("extension = ?")
            params.append(extension)
        if criteria.min_size is not None:
            clauses.append("size >= ?")
            params.append(criteria.min_size)
        if criteria.max_size is not None:
            clauses.append("size <= ?")
            params.append(criteria.max_size)
        if criteria.modified_after is not None:
            clauses.append("modified_at >= ?")
            params.append(criteria.modified_after)
        if criteria.modified_before is not None:
            clauses.append("modified_at <= ?")
            params.append(criteria.modified_before)

        if clauses:
            query += " WHERE " + " AND ".join(clauses)

        sort_column = self.VALID_SORTS.get(criteria.sort_by, "name")
        sort_order = "DESC" if criteria.sort_order.lower() == "desc" else "ASC"
        query += f" ORDER BY {sort_column} {sort_order}, name ASC LIMIT ? OFFSET ?"
        params.extend([max(criteria.limit, 1), max(criteria.offset, 0)])

        rows = self.connection.execute(query, params).fetchall()
        return [self._row_to_metadata(row) for row in rows]

    def count(self, criteria: SearchCriteria) -> int:
        limited = SearchCriteria(
            name=criteria.name,
            extension=criteria.extension,
            min_size=criteria.min_size,
            max_size=criteria.max_size,
            modified_after=criteria.modified_after,
            modified_before=criteria.modified_before,
            sort_by=criteria.sort_by,
            sort_order=criteria.sort_order,
            limit=10_000_000,
            offset=0,
        )
        return len(self.search(limited))

    def recently_added(self, limit: int = 50) -> list[FileMetadata]:
        rows = self.connection.execute(
            "SELECT * FROM files ORDER BY indexed_at DESC, modified_at DESC LIMIT ?",
            (max(limit, 1),),
        ).fetchall()
        return [self._row_to_metadata(row) for row in rows]

    def duplicate_groups(self, limit: int = 100) -> list[list[FileMetadata]]:
        rows = self.connection.execute(
            """
            SELECT size, name
            FROM files
            GROUP BY size, name
            HAVING COUNT(*) > 1
            ORDER BY size DESC, name ASC
            LIMIT ?
            """,
            (max(limit, 1),),
        ).fetchall()

        groups: list[list[FileMetadata]] = []
        for row in rows:
            file_rows = self.connection.execute(
                "SELECT * FROM files WHERE size = ? AND name = ? ORDER BY path ASC",
                (row["size"], row["name"]),
            ).fetchall()
            groups.append([self._row_to_metadata(file_row) for file_row in file_rows])
        return groups

    def total_files(self) -> int:
        row = self.connection.execute("SELECT COUNT(*) AS count FROM files").fetchone()
        return int(row["count"])

    def close(self) -> None:
        self.connection.close()

    @staticmethod
    def _row_to_metadata(row: sqlite3.Row) -> FileMetadata:
        return FileMetadata(
            path=row["path"],
            name=row["name"],
            extension=row["extension"],
            size=int(row["size"]),
            modified_at=float(row["modified_at"]),
            indexed_at=float(row["indexed_at"]),
        )
