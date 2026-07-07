"""High-level application service for scanning and querying files."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from .models import FileMetadata, SearchCriteria
from .scanner import FileScanner
from .storage import FileIndex


class FileSearchService:
    """Coordinates scanning, indexing, searching, and duplicate discovery."""

    def __init__(self, database_path: str | Path = "file_index.sqlite3") -> None:
        self.index = FileIndex(database_path)
        self.scanner = FileScanner()

    def build_index(
        self,
        root: str | Path,
        progress: Callable[[str], None] | None = None,
    ) -> tuple[int, list[str]]:
        files = self.scanner.scan(root, progress)
        count = self.index.replace_all(files)
        return count, list(self.scanner.errors)

    def search(self, criteria: SearchCriteria) -> list[FileMetadata]:
        return self.index.search(criteria)

    def recently_added(self, limit: int = 50) -> list[FileMetadata]:
        return self.index.recently_added(limit)

    def duplicate_groups(self, limit: int = 100) -> list[list[FileMetadata]]:
        return self.index.duplicate_groups(limit)

    def total_files(self) -> int:
        return self.index.total_files()

    def close(self) -> None:
        self.index.close()
