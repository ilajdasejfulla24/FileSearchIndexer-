"""Recursive filesystem scanning."""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Callable, Iterable

from .models import FileMetadata

ProgressCallback = Callable[[str], None]


class FileScanner:
    """Scans directories and converts readable files into metadata records."""

    def __init__(self, follow_symlinks: bool = False) -> None:
        self.follow_symlinks = follow_symlinks
        self.errors: list[str] = []

    def scan(self, root: str | Path, progress: ProgressCallback | None = None) -> list[FileMetadata]:
        root_path = Path(root).expanduser()
        if not root_path.exists():
            raise FileNotFoundError(f"Directory does not exist: {root_path}")
        if not root_path.is_dir():
            raise NotADirectoryError(f"Path is not a directory: {root_path}")

        self.errors.clear()
        indexed_at = time.time()
        files: list[FileMetadata] = []

        for current_root, dirnames, filenames in os.walk(root_path, followlinks=self.follow_symlinks):
            current_path = Path(current_root)
            if progress:
                progress(str(current_path))

            if not self.follow_symlinks:
                dirnames[:] = [
                    dirname for dirname in dirnames if not (current_path / dirname).is_symlink()
                ]

            for filename in filenames:
                path = current_path / filename
                try:
                    if path.is_symlink() and not self.follow_symlinks:
                        continue
                    if not path.is_file():
                        continue
                    files.append(FileMetadata.from_path(path, indexed_at))
                except OSError as exc:
                    self.errors.append(f"{path}: {exc}")

        return files

    @staticmethod
    def iter_extensions(files: Iterable[FileMetadata]) -> list[str]:
        return sorted({file.extension for file in files if file.extension})
