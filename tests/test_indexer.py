from __future__ import annotations

import os
import time
from pathlib import Path

from file_indexer.models import SearchCriteria
from file_indexer.search import FileSearchService


def write_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_scan_search_filter_sort_recent_and_duplicates(tmp_path: Path) -> None:
    root = tmp_path / "files"
    write_file(root / "alpha.txt", "hello")
    write_file(root / "nested" / "beta.py", "print('ok')")
    write_file(root / "copy" / "alpha.txt", "hello")

    older = time.time() - 86_400
    os.utime(root / "nested" / "beta.py", (older, older))

    service = FileSearchService(tmp_path / "index.sqlite3")
    try:
        count, errors = service.build_index(root)
        assert count == 3
        assert errors == []

        txt_results = service.search(SearchCriteria(extension="txt", sort_by="size"))
        assert [result.name for result in txt_results] == ["alpha.txt", "alpha.txt"]

        name_results = service.search(SearchCriteria(name="bet", min_size=1, sort_by="date"))
        assert len(name_results) == 1
        assert name_results[0].extension == "py"

        recent = service.recently_added(limit=2)
        assert len(recent) == 2

        duplicate_groups = service.duplicate_groups()
        assert len(duplicate_groups) == 1
        assert {Path(file.path).parent.name for file in duplicate_groups[0]} == {"files", "copy"}
    finally:
        service.close()
