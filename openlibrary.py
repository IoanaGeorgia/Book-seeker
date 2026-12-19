import requests
from config import OPEN_LIBRARY_SEARCH_URL
from rendering import escape_attr, format_error


def book_searcher(book_term):
    try:
        headers = {"User-Agent": "FlaskBookSearch/1.0 (local learning project)"}
        params = {"q": book_term, "limit": 10}
        response = requests.get(
            OPEN_LIBRARY_SEARCH_URL,
            params=params,
            headers=headers,
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
    except requests.Timeout:
        return format_error("Open Library took too long to respond. Please try again.")
    except requests.RequestException:
        return format_error("Could not connect to Open Library right now.")
    except ValueError:
        return format_error("Received an invalid response from Open Library.")

    docs = data.get("docs") if isinstance(data, dict) else None
    if not isinstance(docs, list) or not docs:
        return format_error(f'No books found for "{book_term}".')

    items = []
    for doc in docs[:10]:
        if not isinstance(doc, dict):
            continue

        title = doc.get("title") or "Untitled"
        authors = doc.get("author_name") or []
        author_text = (
            ", ".join(authors[:2])
            if isinstance(authors, list) and authors
            else "Unknown author"
        )

        langs = doc.get("language") or []
        language_text = (
            ", ".join(langs[:2])
            if isinstance(langs, list) and langs
            else ""
        )

        year = doc.get("first_publish_year")
        year_text = f" ({year})" if year else ""
        key = doc.get("key") or ""

        link_html = (
            f'<a href="https://openlibrary.org{escape_attr(key)}" target="_blank" rel="noopener noreferrer">{escape_attr(title)}</a>'
            if key
            else escape_attr(title)
        )

        hidden_inputs = (
            f'<input type="hidden" name="book_key" value="{escape_attr(key)}">'
            f'<input type="hidden" name="title" value="{escape_attr(title)}">'
            f'<input type="hidden" name="author" value="{escape_attr(author_text)}">'
            f'<input type="hidden" name="language" value="{escape_attr(language_text)}">'
        )

        actions_html = (
            f'<div class="book-actions">'
            f'<form hx-post="/blacklist" hx-swap="none" style="display:inline;">'
            f"{hidden_inputs}"
            f'<button type="submit">Blacklist</button>'
            f"</form>"
            f'<form hx-post="/want-to-read" hx-swap="none" style="display:inline;">'
            f"{hidden_inputs}"
            f'<button type="submit">Want to read</button>'
            f"</form>"
            f'<form hx-post="/reading" hx-swap="none" style="display:inline;">'
            f"{hidden_inputs}"
            f'<button type="submit">Reading</button>'
            f"</form>"
            f'<form hx-post="/read" hx-swap="none" style="display:inline;">'
            f"{hidden_inputs}"
            f'<button type="submit">Read</button>'
            f"</form>"
            f"</div>"
        )

        items.append(
            f"<li>{link_html} — {escape_attr(author_text)}{year_text}{actions_html}</li>"
        )

    if not items:
        return format_error(f'No readable book results for "{book_term}".')

    return f'<ul class="book-results">{"".join(items)}</ul>'