"""Data models used by the file indexer."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class FileMetadata:
    """Metadata collected for one filesystem entry."""

    path: str
    name: str
    extension: str
    size: int
    modified_at: float
    indexed_at: float

    @property
    def modified_datetime(self) -> datetime:
        return datetime.fromtimestamp(self.modified_at)

    @property
    def indexed_datetime(self) -> datetime:
        return datetime.fromtimestamp(self.indexed_at)

    @classmethod
    def from_path(cls, path: Path, indexed_at: float) -> "FileMetadata":
        stat = path.stat()
        return cls(
            path=str(path.resolve()),
            name=path.name,
            extension=path.suffix.lower().lstrip("."),
            size=stat.st_size,
            modified_at=stat.st_mtime,
            indexed_at=indexed_at,
        )


@dataclass(frozen=True)
class SearchCriteria:
    """Search and filtering options accepted by the index."""

    name: str = ""
    extension: str = ""
    min_size: int | None = None
    max_size: int | None = None
    modified_after: float | None = None
    modified_before: float | None = None
    sort_by: str = "name"
    sort_order: str = "asc"
    limit: int = 100
    offset: int = 0
