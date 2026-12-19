from flask import Flask, Response, jsonify, render_template, request

from db import (
    add_to_blackmail,
    add_to_read,
    add_to_reading,
    add_to_want_to_read,
    delete_book_from_list,
    delete_page_note_by_id,
    fetch_book_meta,
    init_db,
    insert_page_note,
    list_page_notes,
    resolve_meta_table,
    save_book_details,
    save_book_general_note,
    update_page_note_by_id,
)
from openlibrary import book_searcher
from rendering import format_error, render_list_block, render_page_note_item

app = Flask(__name__)
init_db()


def action_response(action_fn):
    book_key = (request.form.get("book_key") or "").strip()
    title = (request.form.get("title") or "").strip()
    author = (request.form.get("author") or "").strip()
    language = (request.form.get("language") or "").strip()
    action_fn(book_key, title, author, language)
    resp = Response("", status=200)
    resp.headers["HX-Trigger"] = "listsUpdated"
    return resp


@app.route("/")
def home():
    lists_html = {
        "reading": render_list_block("reading", page=1),
        "toread": render_list_block("toread", page=1),
        "read": render_list_block("read", page=1),
        "blackmail": render_list_block("blackmail", page=1),
    }
    return render_template("index.html", lists_html=lists_html)


@app.route("/lists")
def lists_view():
    tab = (request.args.get("tab") or "toread").strip().lower()
    page = request.args.get("page", 1)
    q = request.args.get("q", "")
    return render_list_block(tab, page=page, q=q)


@app.route("/search-book", methods=["POST"])
def search_book():
    book_term = (request.form.get("book_term") or "").strip()
    if not book_term:
        return format_error("You need to search something first.")
    return book_searcher(book_term)


@app.route("/delete-book", methods=["POST"])
def delete_book():
    tab = (request.form.get("tab") or "toread").strip().lower()
    page = request.form.get("page", 1)
    q = request.form.get("q", "")
    book_id = request.form.get("book_id")
    delete_book_from_list(tab, book_id)
    return render_list_block(tab, page=page, q=q)


@app.route("/blacklist", methods=["POST"])
def blacklist_book():
    return action_response(add_to_blackmail)


@app.route("/want-to-read", methods=["POST"])
def want_to_read_book():
    return action_response(add_to_want_to_read)


@app.route("/reading", methods=["POST"])
def reading_book():
    return action_response(add_to_reading)


@app.route("/read", methods=["POST"])
def read_book():
    return action_response(add_to_read)


# --- Reading & Read Modal Routes ---

@app.route("/reading/meta/<tab>/<int:book_id>", methods=["GET"])
def get_reading_meta(tab, book_id):
    tab_key, table = resolve_meta_table(tab)
    if not table:
        return jsonify({"error": "Invalid tab"}), 400

    row = fetch_book_meta(tab_key, book_id)
    if not row:
        return jsonify({"error": "Book not found"}), 404

    row["tab"] = tab_key
    row["page_notes"] = list_page_notes(tab_key, book_id)
    return jsonify(row)


@app.route("/reading/save-details", methods=["POST"])
def save_reading_details():
    tab_key, table = resolve_meta_table(request.form.get("tab") or "reading")
    book_id = request.form.get("book_id")
    if not table or not book_id:
        return Response("", status=400)

    current_page_raw = (request.form.get("current_page") or "").strip()
    book_format = (request.form.get("format") or "physical").strip()
    details = {
        "current_page": int(current_page_raw) if current_page_raw.isdigit() else None,
        "format": book_format if book_format in ("physical", "online") else "physical",
        "online_site": (request.form.get("online_site") or "").strip(),
        "from_library": 1 if request.form.get("from_library") else 0,
        "library_name": (request.form.get("library_name") or "").strip(),
        "library_location": (request.form.get("library_location") or "").strip(),
        "borrow_date": (request.form.get("borrow_date") or "").strip(),
        "return_date": (request.form.get("return_date") or "").strip(),
    }

    save_book_details(tab_key, book_id, details)
    resp = Response("", status=200)
    resp.headers["HX-Trigger"] = "listsUpdated"
    return resp


@app.route("/reading/save-general-note", methods=["POST"])
def save_general_note():
    tab_key, table = resolve_meta_table(request.form.get("tab") or "reading")
    book_id = request.form.get("book_id")
    general_notes = request.form.get("general_notes") or ""
    if not table or not book_id:
        return Response("", status=400)

    save_book_general_note(tab_key, book_id, general_notes)
    resp = Response("", status=200)
    resp.headers["HX-Trigger"] = "listsUpdated"
    return resp


@app.route("/reading/<tab>/<int:book_id>/page-notes", methods=["GET"])
def get_page_notes(tab, book_id):
    tab_key, table = resolve_meta_table(tab)
    if not table:
        return Response("", status=400)

    rows = list_page_notes(tab_key, book_id)
    if not rows:
        return '<p class="empty-list">No page notes yet.</p>'
    return "".join(render_page_note_item(r) for r in rows)


@app.route("/reading/add-page-note", methods=["POST"])
def add_page_note():
    tab_key, table = resolve_meta_table(request.form.get("tab") or "reading")
    book_id = request.form.get("book_id")
    page_number = request.form.get("page_number")
    note_text = (request.form.get("note_text") or "").strip()

    if not table or not book_id or not page_number or not note_text:
        return Response("", status=400)

    new_id = insert_page_note(tab_key, book_id, page_number, note_text)
    return render_page_note_item(
        {"id": new_id, "page_number": page_number, "note_text": note_text}
    )

@app.route("/reading/edit-page-note", methods=["POST"])
def edit_page_note():
    note_id = request.form.get("note_id")
    page_number = (request.form.get("page_number") or "").strip()
    note_text = (request.form.get("note_text") or "").strip()

    if not note_id or not page_number.isdigit() or int(page_number) < 1 or not note_text:
        return Response("", status=400)

    update_page_note_by_id(note_id, int(page_number), note_text)
    return render_page_note_item(
        {"id": int(note_id), "page_number": int(page_number), "note_text": note_text}
    )

@app.route("/reading/delete-page-note", methods=["POST"])
def delete_page_note():
    note_id = request.form.get("note_id")
    if note_id:
        delete_page_note_by_id(note_id)
    return Response("", status=200)


if __name__ == "__main__":
    app.run(debug=True)