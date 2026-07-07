"""Tkinter GUI for the local file search indexer."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .formatting import format_timestamp, human_size, parse_date
from .models import FileMetadata, SearchCriteria
from .search import FileSearchService


class FileIndexerApp:
    """Desktop application for indexing and searching local files."""

    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("File Search Indexer")
        self.root.geometry("1100x700")
        self.root.minsize(900, 560)

        self.service = FileSearchService()
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.page = 0
        self.current_results: list[FileMetadata] = []

        self.directory_var = tk.StringVar(value=str(Path.home()))
        self.status_var = tk.StringVar(value=f"Ready. Indexed files: {self.service.total_files()}")
        self.name_var = tk.StringVar()
        self.extension_var = tk.StringVar()
        self.min_size_var = tk.StringVar()
        self.max_size_var = tk.StringVar()
        self.after_var = tk.StringVar()
        self.before_var = tk.StringVar()
        self.sort_var = tk.StringVar(value="name")
        self.order_var = tk.StringVar(value="asc")
        self.limit_var = tk.StringVar(value="100")
        self.page_var = tk.StringVar(value="Page 1")

        self._build_layout()
        self._poll_events()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def run(self) -> None:
        self.root.mainloop()

    def _build_layout(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(2, weight=1)

        scan_frame = ttk.LabelFrame(self.root, text="Index")
        scan_frame.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 6))
        scan_frame.columnconfigure(1, weight=1)

        ttk.Label(scan_frame, text="Folder").grid(row=0, column=0, padx=8, pady=8)
        ttk.Entry(scan_frame, textvariable=self.directory_var).grid(
            row=0, column=1, sticky="ew", padx=8, pady=8
        )
        ttk.Button(scan_frame, text="Browse", command=self._browse).grid(row=0, column=2, padx=4)
        ttk.Button(scan_frame, text="Scan", command=self._scan).grid(row=0, column=3, padx=8)

        filters = ttk.LabelFrame(self.root, text="Search")
        filters.grid(row=1, column=0, sticky="ew", padx=12, pady=6)
        for column in range(10):
            filters.columnconfigure(column, weight=1)

        self._add_labeled_entry(filters, "Name", self.name_var, 0, 0)
        self._add_labeled_entry(filters, "Extension", self.extension_var, 0, 2)
        self._add_labeled_entry(filters, "Min bytes", self.min_size_var, 0, 4)
        self._add_labeled_entry(filters, "Max bytes", self.max_size_var, 0, 6)
        self._add_labeled_entry(filters, "Limit", self.limit_var, 0, 8)

        self._add_labeled_entry(filters, "After", self.after_var, 1, 0)
        self._add_labeled_entry(filters, "Before", self.before_var, 1, 2)

        ttk.Label(filters, text="Sort").grid(row=1, column=4, sticky="w", padx=(8, 2), pady=6)
        ttk.Combobox(
            filters,
            textvariable=self.sort_var,
            values=("name", "size", "date"),
            state="readonly",
            width=10,
        ).grid(row=1, column=5, sticky="ew", padx=(2, 8), pady=6)

        ttk.Label(filters, text="Order").grid(row=1, column=6, sticky="w", padx=(8, 2), pady=6)
        ttk.Combobox(
            filters,
            textvariable=self.order_var,
            values=("asc", "desc"),
            state="readonly",
            width=10,
        ).grid(row=1, column=7, sticky="ew", padx=(2, 8), pady=6)

        ttk.Button(filters, text="Search", command=self._search).grid(row=1, column=8, padx=4)
        ttk.Button(filters, text="Clear", command=self._clear_filters).grid(row=1, column=9, padx=8)

        results_frame = ttk.Frame(self.root)
        results_frame.grid(row=2, column=0, sticky="nsew", padx=12, pady=6)
        results_frame.columnconfigure(0, weight=1)
        results_frame.rowconfigure(0, weight=1)

        columns = ("name", "extension", "size", "modified", "path")
        self.tree = ttk.Treeview(results_frame, columns=columns, show="headings")
        self.tree.heading("name", text="Name")
        self.tree.heading("extension", text="Ext")
        self.tree.heading("size", text="Size")
        self.tree.heading("modified", text="Modified")
        self.tree.heading("path", text="Path")
        self.tree.column("name", width=220, anchor="w")
        self.tree.column("extension", width=70, anchor="w")
        self.tree.column("size", width=100, anchor="e")
        self.tree.column("modified", width=160, anchor="w")
        self.tree.column("path", width=520, anchor="w")
        self.tree.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(results_frame, orient="vertical", command=self.tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scrollbar.set)

        action_frame = ttk.Frame(self.root)
        action_frame.grid(row=3, column=0, sticky="ew", padx=12, pady=6)
        action_frame.columnconfigure(3, weight=1)
        ttk.Button(action_frame, text="Previous", command=self._previous_page).grid(row=0, column=0)
        ttk.Label(action_frame, textvariable=self.page_var).grid(row=0, column=1, padx=12)
        ttk.Button(action_frame, text="Next", command=self._next_page).grid(row=0, column=2)
        ttk.Button(action_frame, text="Recently Added", command=self._recently_added).grid(
            row=0, column=4, padx=4
        )
        ttk.Button(action_frame, text="Possible Duplicates", command=self._duplicates).grid(
            row=0, column=5, padx=4
        )

        status = ttk.Label(self.root, textvariable=self.status_var, anchor="w")
        status.grid(row=4, column=0, sticky="ew", padx=12, pady=(0, 12))

    @staticmethod
    def _add_labeled_entry(
        parent: ttk.Widget,
        label: str,
        variable: tk.StringVar,
        row: int,
        column: int,
    ) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=column, sticky="w", padx=(8, 2), pady=6)
        ttk.Entry(parent, textvariable=variable, width=14).grid(
            row=row, column=column + 1, sticky="ew", padx=(2, 8), pady=6
        )

    def _browse(self) -> None:
        selected = filedialog.askdirectory(initialdir=self.directory_var.get() or str(Path.home()))
        if selected:
            self.directory_var.set(selected)

    def _scan(self) -> None:
        directory = self.directory_var.get().strip()
        if not directory:
            messagebox.showwarning("Missing folder", "Choose a folder to scan.")
            return

        self.status_var.set("Scanning...")
        thread = threading.Thread(target=self._scan_worker, args=(directory,), daemon=True)
        thread.start()

    def _scan_worker(self, directory: str) -> None:
        try:
            count, errors = self.service.build_index(
                directory,
                progress=lambda path: self.events.put(("progress", path)),
            )
            self.events.put(("scan_done", (count, errors)))
        except Exception as exc:
            self.events.put(("error", str(exc)))

    def _search(self) -> None:
        self.page = 0
        self._run_search()

    def _run_search(self) -> None:
        try:
            criteria = self._criteria()
        except ValueError as exc:
            messagebox.showerror("Invalid filter", str(exc))
            return

        results = self.service.search(criteria)
        self._set_results(results)
        self.page_var.set(f"Page {self.page + 1}")
        self.status_var.set(f"Showing {len(results)} result(s). Indexed files: {self.service.total_files()}")

    def _criteria(self) -> SearchCriteria:
        limit = self._parse_int(self.limit_var.get(), "Limit", default=100)
        min_size = self._parse_optional_int(self.min_size_var.get(), "Min bytes")
        max_size = self._parse_optional_int(self.max_size_var.get(), "Max bytes")
        after = parse_date(self.after_var.get())
        before = parse_date(self.before_var.get())
        return SearchCriteria(
            name=self.name_var.get().strip(),
            extension=self.extension_var.get().strip(),
            min_size=min_size,
            max_size=max_size,
            modified_after=after,
            modified_before=before,
            sort_by=self.sort_var.get(),
            sort_order=self.order_var.get(),
            limit=limit,
            offset=self.page * limit,
        )

    @staticmethod
    def _parse_optional_int(value: str, label: str) -> int | None:
        value = value.strip()
        if not value:
            return None
        return FileIndexerApp._parse_int(value, label)

    @staticmethod
    def _parse_int(value: str, label: str, default: int | None = None) -> int:
        value = value.strip()
        if not value and default is not None:
            return default
        try:
            parsed = int(value)
        except ValueError as exc:
            raise ValueError(f"{label} must be a whole number.") from exc
        if parsed < 0:
            raise ValueError(f"{label} cannot be negative.")
        return parsed

    def _set_results(self, results: list[FileMetadata]) -> None:
        self.current_results = results
        self.tree.delete(*self.tree.get_children())
        for file in results:
            self.tree.insert(
                "",
                "end",
                values=(
                    file.name,
                    file.extension or "-",
                    human_size(file.size),
                    format_timestamp(file.modified_at),
                    file.path,
                ),
            )

    def _clear_filters(self) -> None:
        for variable in (
            self.name_var,
            self.extension_var,
            self.min_size_var,
            self.max_size_var,
            self.after_var,
            self.before_var,
        ):
            variable.set("")
        self.limit_var.set("100")
        self.sort_var.set("name")
        self.order_var.set("asc")
        self.page = 0
        self._run_search()

    def _previous_page(self) -> None:
        if self.page > 0:
            self.page -= 1
            self._run_search()

    def _next_page(self) -> None:
        try:
            limit = self._parse_int(self.limit_var.get(), "Limit", default=100)
        except ValueError as exc:
            messagebox.showerror("Invalid limit", str(exc))
            return
        if len(self.current_results) >= limit:
            self.page += 1
            self._run_search()

    def _recently_added(self) -> None:
        try:
            limit = self._parse_int(self.limit_var.get(), "Limit", default=50)
        except ValueError as exc:
            messagebox.showerror("Invalid limit", str(exc))
            return
        results = self.service.recently_added(limit)
        self.page = 0
        self.page_var.set("Recent")
        self._set_results(results)
        self.status_var.set(f"Showing {len(results)} recently indexed file(s).")

    def _duplicates(self) -> None:
        groups = self.service.duplicate_groups()
        flattened: list[FileMetadata] = []
        for group in groups:
            flattened.extend(group)
        self.page = 0
        self.page_var.set("Duplicates")
        self._set_results(flattened)
        self.status_var.set(
            f"Showing {len(groups)} possible duplicate group(s), matched by name and size."
        )

    def _poll_events(self) -> None:
        try:
            while True:
                event, payload = self.events.get_nowait()
                if event == "progress":
                    self.status_var.set(f"Scanning: {payload}")
                elif event == "scan_done":
                    count, errors = payload
                    message = f"Scan complete. Indexed {count} file(s)."
                    if errors:
                        message += f" Skipped {len(errors)} item(s)."
                    self.status_var.set(message)
                    self._search()
                    if errors:
                        messagebox.showwarning(
                            "Scan completed with warnings",
                            "\n".join(errors[:10])
                            + ("\n..." if len(errors) > 10 else ""),
                        )
                elif event == "error":
                    self.status_var.set("Scan failed.")
                    messagebox.showerror("Scan failed", str(payload))
        except queue.Empty:
            pass
        self.root.after(150, self._poll_events)

    def _on_close(self) -> None:
        self.service.close()
        self.root.destroy()
