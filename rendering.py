from urllib.parse import quote_plus
from config import PER_PAGE
from db import get_paginated_list


def format_error(message):
    return f'<span class="result-error">{message}</span>'


def escape_attr(value):
    return (
        str(value or "")
        .replace("&", "&")
        .replace("'", "'")
        .replace("<", "<")
        .replace(">", ">")
    )


def render_page_note_item(note):
    note_id = int(note["id"])
    page_safe = escape_attr(note["page_number"])
    text_safe = escape_attr(note["note_text"])

    return (
        f'<div class="page-note-item" id="page-note-{note_id}" '
        f'data-note-id="{note_id}" '
        f'data-page="{page_safe}" '
        f'data-text="{text_safe}">'
        f'<div class="page-note-content">'
        f'<strong>Page {page_safe}:</strong> {text_safe}'
        f'</div>'
        f'<div class="page-note-actions">'
        f'<button type="button" class="edit-btn" title="Edit note" '
        f'onclick="startEditPageNote({note_id})">✎</button>'
        f'<button type="button" class="delete-btn" title="Delete note" '
        f'hx-post="/reading/delete-page-note" '
        f'hx-vals=\'{{"note_id": {note_id}}}\' '
        f'hx-target="#page-note-{note_id}" '
        f'hx-swap="outerHTML">×</button>'
        f'</div>'
        f'</div>'
    )


def render_list_block(tab_key, page=1, q=""):
    data = get_paginated_list(tab_key, page=page, per_page=PER_PAGE, q=q)
    container_id = f"list-{data['tab']}"
    loader_id = f"list-loader-{data['tab']}"
    q_safe = escape_attr(data["q"])
    q_enc = quote_plus(data["q"])

    if data["books"]:
        lis = []
        for b in data["books"]:
            title_safe = escape_attr(b["title"])
            author_safe = escape_attr(b["author"] or "Unknown author")
            if b.get("book_key"):
                book_html = (
                    f'<a href="https://openlibrary.org{escape_attr(b["book_key"])}" '
                    f'target="_blank" rel="noopener noreferrer">{title_safe}</a>'
                )
            else:
                book_html = title_safe

            notes_btn = ""
            if data["tab"] in ("reading", "read"):
                notes_btn = (
                    f'<button type="button" class="notes-btn" '
                    f'data-id="{b["id"]}" '
                    f'data-tab="{escape_attr(data["tab"])}" '
                    f'data-title="{title_safe}" '
                    f'onclick="openReadingModalFromBtn(this)">Notes</button>'
                )

            delete_form = (
                f'<form hx-post="/delete-book" '
                f'hx-target="#{container_id}" hx-swap="outerHTML" '
                f'class="delete-book-form">'
                f'<input type="hidden" name="tab" value="{escape_attr(data["tab"])}">'
                f'<input type="hidden" name="page" value="{data["page"]}">'
                f'<input type="hidden" name="q" value="{q_safe}">'
                f'<input type="hidden" name="book_id" value="{b["id"]}">'
                f'<button type="submit" class="delete-btn" title="Remove">×</button>'
                f"</form>"
            )
            lis.append(
                f'<li class="saved-book-item">'
                f'<span class="saved-book-text">{book_html} — {author_safe}</span>'
                f'<div class="item-actions">{notes_btn}{delete_form}</div>'
                f"</li>"
            )
        list_html = f'<ul class="saved-books">{"".join(lis)}</ul>'
    else:
        empty_msg = (
            f'No books found for "{q_safe}".'
            if data["q"]
            else "No books in this list yet."
        )
        list_html = f'<p class="empty-list">{empty_msg}</p>'

    prev_page = max(1, data["page"] - 1)
    next_page = min(data["total_pages"], data["page"] + 1)

    prev_btn = (
        f'<button type="button" class="page-btn" '
        f'hx-get="/lists?tab={data["tab"]}&page={prev_page}&q={q_enc}" '
        f'hx-target="#{container_id}" hx-swap="outerHTML" '
        f'hx-indicator="#{loader_id}">Prev</button>'
        if data["page"] > 1
        else '<button type="button" class="page-btn" disabled>Prev</button>'
    )

    next_btn = (
        f'<button type="button" class="page-btn" '
        f'hx-get="/lists?tab={data["tab"]}&page={next_page}&q={q_enc}" '
        f'hx-target="#{container_id}" hx-swap="outerHTML" '
        f'hx-indicator="#{loader_id}">Next</button>'
        if data["page"] < data["total_pages"]
        else '<button type="button" class="page-btn" disabled>Next</button>'
    )

    search_form = (
        f'<form class="list-search-form" onsubmit="event.preventDefault();">'
        f'<input type="search" name="q" value="{q_safe}" '
        f'placeholder="Filter by title or author..." '
        f'oninput="triggerDebouncedListSearch(this, \'{data["tab"]}\')" '
        f'onsearch="triggerDebouncedListSearch(this, \'{data["tab"]}\', 0)">'
        f'<span id="{loader_id}" class="htmx-indicator mini-loader" aria-hidden="true"></span>'
        f"</form>"
    )

    return (
        f'<section id="{container_id}" class="saved-list-card" data-q="{q_safe}">'
        f'<div class="list-header">'
        f'<h3>{escape_attr(data["label"])} ({data["total"]})</h3>'
        f'<span class="page-info">Page {data["page"]} / {data["total_pages"]}</span>'
        f"</div>"
        f"{search_form}"
        f"{list_html}"
        f'<div class="pagination-controls">{prev_btn}{next_btn}</div>'
        f"</section>"
    )