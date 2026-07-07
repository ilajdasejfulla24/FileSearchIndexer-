"""Entry point for the File Search Indexer GUI."""

from file_indexer.gui import FileIndexerApp


def main() -> None:
    app = FileIndexerApp()
    app.run()


if __name__ == "__main__":
    main()
