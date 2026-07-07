# File Search Indexer

A local Tkinter application that recursively scans folders, stores file metadata in SQLite, and searches indexed files by name, extension, size, and modified date.

## Features

- Recursive scanner for file path, name, extension, size, modified date, and indexed date.
- SQLite index stored in `file_index.sqlite3`.
- Search by partial name and exact extension.
- Filter by minimum and maximum size in bytes.
- Filter by modified date using `YYYY-MM-DD` or `YYYY-MM-DD HH:MM:SS`.
- Sort by name, size, or date in ascending or descending order.
- Result limits and previous/next pagination.
- Tkinter GUI with scan, search, recently added, and possible duplicate views.
- Possible duplicate finder based on matching file name and size.
- Error handling for missing directories, invalid filters, and unreadable files.

## Requirements

- Python 3.10 or newer.
- Tkinter, which is included with most Python installations.
- No third-party runtime packages are required.

## Run

```powershell
python main.py
```

Choose a folder, click **Scan**, then use the search filters.

## Testing

The tests use `pytest`.

```powershell
python -m pip install pytest
python -m pytest
```

## Project Structure

- `main.py` starts the GUI.
- `file_indexer/scanner.py` recursively scans directories.
- `file_indexer/storage.py` manages the SQLite index.
- `file_indexer/search.py` coordinates indexing and searching.
- `file_indexer/gui.py` contains the Tkinter application.
- `tests/test_indexer.py` covers the scanner, search filters, sorting, recent results, and duplicate detection.

## Notes

The duplicate finder is intentionally fast: it flags files with the same name and byte size. It does not hash file contents, so results should be treated as possible duplicates.

## Screenshot

![File Search Indexer GUI](screenshots/app-overview.svg)
