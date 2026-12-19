from pathlib import Path

OPEN_LIBRARY_SEARCH_URL = "https://openlibrary.org/search.json"
DB_PATH = Path(__file__).resolve().parent / "books.db"

TABLES = ("books_blackmail", "books_toread", "books_reading", "books_read")
META_TABLES = ("books_reading", "books_read")

LIST_CONFIG = {
    "toread": {"table": "books_toread", "title": "Want to Read"},
    "reading": {"table": "books_reading", "title": "Reading"},
    "read": {"table": "books_read", "title": "Read"},
    "blackmail": {"table": "books_blackmail", "title": "Blacklist"},
}

PER_PAGE = 5

EXTRA_BOOK_COLS = {
    "current_page": "INTEGER",
    "format": "TEXT DEFAULT 'physical'",
    "online_site": "TEXT DEFAULT ''",
    "from_library": "INTEGER DEFAULT 0",
    "library_name": "TEXT DEFAULT ''",
    "library_location": "TEXT DEFAULT ''",
    "borrow_date": "TEXT DEFAULT ''",
    "return_date": "TEXT DEFAULT ''",
}