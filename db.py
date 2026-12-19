import math
import sqlite3
from config import DB_PATH, EXTRA_BOOK_COLS, LIST_CONFIG, META_TABLES, PER_PAGE, TABLES


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def resolve_meta_table(tab_key):
    key = (tab_key or "").strip().lower()
    cfg = LIST_CONFIG.get(key)
    if cfg and cfg["table"] in META_TABLES:
        return key, cfg["table"]
    return None, None


def init_db():
    with get_db_connection() as conn:
        for table in TABLES:
            conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {table} (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    book_key TEXT,
                    title TEXT NOT NULL,
                    author TEXT,
                    language TEXT,
                    notes TEXT DEFAULT ''
                )
                """
            )
            conn.execute(
                f"CREATE INDEX IF NOT EXISTS idx_{table}_key ON {table} (book_key)"
            )

        for table in META_TABLES:
            existing_cols = {
                row["name"]
                for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
            }
            for col_name, col_def in EXTRA_BOOK_COLS.items():
                if col_name not in existing_cols:
                    conn.execute(
                        f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}"
                    )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reading_page_notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tab TEXT NOT NULL DEFAULT 'reading',
                book_id INTEGER NOT NULL,
                page_number INTEGER NOT NULL,
                note_text TEXT NOT NULL
            )
            """
        )
        note_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(reading_page_notes)").fetchall()
        }
        if "tab" not in note_cols:
            conn.execute(
                "ALTER TABLE reading_page_notes ADD COLUMN tab TEXT NOT NULL DEFAULT 'reading'"
            )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_page_notes_tab_book
            ON reading_page_notes (tab, book_id)
            """
        )
        conn.commit()


def move_book_to_table(target_table, book_key, title, author, language):
    if target_table not in TABLES:
        return

    clean_key = (book_key or "").strip()
    clean_title = (title or "Untitled").strip()
    clean_author = (author or "Unknown author").strip()
    clean_lang = (language or "").strip() or None

    with get_db_connection() as conn:
        preserved_meta = None
        preserved_notes = ""
        preserved_page_notes = []

        for table in TABLES:
            if clean_key:
                existing_rows = conn.execute(
                    f"SELECT * FROM {table} WHERE book_key = ?",
                    (clean_key,),
                ).fetchall()
            else:
                existing_rows = conn.execute(
                    f"SELECT * FROM {table} WHERE title = ? AND author = ?",
                    (clean_title, clean_author),
                ).fetchall()

            if existing_rows:
                first = dict(existing_rows[0])
                preserved_notes = first.get("notes") or preserved_notes
                if table in META_TABLES and preserved_meta is None:
                    preserved_meta = first
                if table in META_TABLES:
                    tab_for_table = "reading" if table == "books_reading" else "read"
                    for r in existing_rows:
                        p_notes = conn.execute(
                            """
                            SELECT page_number, note_text
                            FROM reading_page_notes
                            WHERE tab = ? AND book_id = ?
                            """,
                            (tab_for_table, r["id"]),
                        ).fetchall()
                        preserved_page_notes.extend([dict(pn) for pn in p_notes])
                        conn.execute(
                            "DELETE FROM reading_page_notes WHERE tab = ? AND book_id = ?",
                            (tab_for_table, r["id"]),
                        )

            if clean_key:
                conn.execute(f"DELETE FROM {table} WHERE book_key = ?", (clean_key,))
            else:
                conn.execute(
                    f"DELETE FROM {table} WHERE title = ? AND author = ?",
                    (clean_title, clean_author),
                )

        if target_table in META_TABLES:
            meta = preserved_meta or {}
            cur = conn.execute(
                f"""
                INSERT INTO {target_table} (
                    book_key, title, author, language, notes,
                    current_page, format, online_site, from_library,
                    library_name, library_location, borrow_date, return_date
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_key or None,
                    clean_title,
                    clean_author,
                    clean_lang,
                    preserved_notes,
                    meta.get("current_page"),
                    meta.get("format") or "physical",
                    meta.get("online_site") or "",
                    meta.get("from_library") or 0,
                    meta.get("library_name") or "",
                    meta.get("library_location") or "",
                    meta.get("borrow_date") or "",
                    meta.get("return_date") or "",
                ),
            )
            new_book_id = cur.lastrowid
            target_tab = "reading" if target_table == "books_reading" else "read"
            for pn in preserved_page_notes:
                conn.execute(
                    """
                    INSERT INTO reading_page_notes (tab, book_id, page_number, note_text)
                    VALUES (?, ?, ?, ?)
                    """,
                    (target_tab, new_book_id, pn["page_number"], pn["note_text"]),
                )
        else:
            conn.execute(
                f"""
                INSERT INTO {target_table} (book_key, title, author, language, notes)
                VALUES (?, ?, ?, ?, ?)
                """,
                (clean_key or None, clean_title, clean_author, clean_lang, preserved_notes),
            )
        conn.commit()


def add_to_blackmail(book_key, title, author="", language=""):
    move_book_to_table("books_blackmail", book_key, title, author, language)


def add_to_want_to_read(book_key, title, author="", language=""):
    move_book_to_table("books_toread", book_key, title, author, language)


def add_to_reading(book_key, title, author="", language=""):
    move_book_to_table("books_reading", book_key, title, author, language)


def add_to_read(book_key, title, author="", language=""):
    move_book_to_table("books_read", book_key, title, author, language)


def get_paginated_list(tab_key, page=1, per_page=PER_PAGE, q=""):
    config = LIST_CONFIG.get(tab_key, LIST_CONFIG["toread"])
    table = config["table"]
    clean_q = (q or "").strip()

    try:
        page_num = max(1, int(page))
    except (TypeError, ValueError):
        page_num = 1

    where_sql = ""
    params = []
    if clean_q:
        like = f"%{clean_q}%"
        where_sql = " WHERE title LIKE ? OR author LIKE ?"
        params.extend([like, like])

    with get_db_connection() as conn:
        total = conn.execute(
            f"SELECT COUNT(*) AS cnt FROM {table}{where_sql}",
            params,
        ).fetchone()["cnt"]
        total_pages = max(1, math.ceil(total / per_page))
        if page_num > total_pages:
            page_num = total_pages

        offset = (page_num - 1) * per_page
        select_cols = (
            """
            id, book_key, title, author, language, notes,
            current_page, format, online_site, from_library,
            library_name, library_location, borrow_date, return_date
            """
            if table in META_TABLES
            else "id, book_key, title, author, language, notes"
        )
        rows = conn.execute(
            f"""
            SELECT {select_cols}
            FROM {table}
            {where_sql}
            ORDER BY id DESC
            LIMIT ? OFFSET ?
            """,
            [*params, per_page, offset],
        ).fetchall()

    return {
        "tab": tab_key if tab_key in LIST_CONFIG else "toread",
        "label": config["title"],
        "books": [dict(r) for r in rows],
        "page": page_num,
        "total_pages": total_pages,
        "total": total,
        "q": clean_q,
    }

def delete_book_from_list(tab_key, book_id):
    config = LIST_CONFIG.get(tab_key)
    if not config:
        return
    try:
        item_id = int(book_id)
    except (TypeError, ValueError):
        return

    with get_db_connection() as conn:
        if config["table"] in META_TABLES:
            conn.execute(
                "DELETE FROM reading_page_notes WHERE tab = ? AND book_id = ?",
                (tab_key, item_id),
            )
        conn.execute(f"DELETE FROM {config['table']} WHERE id = ?", (item_id,))
        conn.commit()


def fetch_book_meta(tab_key, book_id):
    _, table = resolve_meta_table(tab_key)
    if not table:
        return None
    with get_db_connection() as conn:
        row = conn.execute(
            f"""
            SELECT id, title, notes, current_page, format, online_site,
                   from_library, library_name, library_location, borrow_date, return_date
            FROM {table}
            WHERE id = ?
            """,
            (book_id,),
        ).fetchone()
    return dict(row) if row else None


def save_book_details(tab_key, book_id, details):
    _, table = resolve_meta_table(tab_key)
    if not table:
        return False
    with get_db_connection() as conn:
        conn.execute(
            f"""
            UPDATE {table}
            SET current_page = ?,
                format = ?,
                online_site = ?,
                from_library = ?,
                library_name = ?,
                library_location = ?,
                borrow_date = ?,
                return_date = ?
            WHERE id = ?
            """,
            (
                details["current_page"],
                details["format"],
                details["online_site"],
                details["from_library"],
                details["library_name"],
                details["library_location"],
                details["borrow_date"],
                details["return_date"],
                int(book_id),
            ),
        )
        conn.commit()
    return True


def save_book_general_note(tab_key, book_id, notes):
    _, table = resolve_meta_table(tab_key)
    if not table:
        return False
    with get_db_connection() as conn:
        conn.execute(
            f"UPDATE {table} SET notes = ? WHERE id = ?",
            (notes, int(book_id)),
        )
        conn.commit()
    return True


def list_page_notes(tab_key, book_id):
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, page_number, note_text
            FROM reading_page_notes
            WHERE tab = ? AND book_id = ?
            ORDER BY page_number ASC, id ASC
            """,
            (tab_key, book_id),
        ).fetchall()
    return [dict(r) for r in rows]


def insert_page_note(tab_key, book_id, page_number, note_text):
    with get_db_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO reading_page_notes (tab, book_id, page_number, note_text)
            VALUES (?, ?, ?, ?)
            """,
            (tab_key, int(book_id), int(page_number), note_text),
        )
        conn.commit()
        return cur.lastrowid


def delete_page_note_by_id(note_id):
    with get_db_connection() as conn:
        conn.execute("DELETE FROM reading_page_notes WHERE id = ?", (int(note_id),))
        conn.commit()

def update_page_note_by_id(note_id, page_number, note_text):
    with get_db_connection() as conn:
        conn.execute(
            """
            UPDATE reading_page_notes
            SET page_number = ?, note_text = ?
            WHERE id = ?
            """,
            (int(page_number), note_text, int(note_id)),
        )
        conn.commit()        