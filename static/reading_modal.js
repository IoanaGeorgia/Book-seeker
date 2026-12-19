let currentTab = "reading";
let currentListQuery = "";
let listSearchTimer = null;
let pendingFocusRestore = null;

function switchBookTab(tabName, btnEl) {
  currentTab = tabName;
  currentListQuery = "";
  const activeBtn =
    btnEl || document.querySelector(`.tab-btn[data-tab="${tabName}"]`);
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.classList.toggle("active", btn === activeBtn);
  });
  htmx.ajax("GET", `/lists?tab=${encodeURIComponent(tabName)}&page=1`, {
    target: "#active-list-container",
    swap: "innerHTML",
  });
}

function triggerDebouncedListSearch(inputEl, tabName, delayMs = 350) {
  clearTimeout(listSearchTimer);
  const query = inputEl.value;
  const cursorPos = inputEl.selectionStart ?? query.length;

  listSearchTimer = setTimeout(() => {
    currentTab = tabName;
    currentListQuery = query;
    pendingFocusRestore = {
      tab: tabName,
      selectionStart: cursorPos,
      selectionEnd: cursorPos,
    };

    const loader = document.getElementById(`list-loader-${tabName}`);
    if (loader) loader.classList.add("htmx-request");

    htmx.ajax(
      "GET",
      `/lists?tab=${encodeURIComponent(tabName)}&page=1&q=${encodeURIComponent(query)}`,
      {
        target: `#list-${tabName}`,
        swap: "outerHTML",
      }
    );
  }, delayMs);
}

document.body.addEventListener("htmx:afterSwap", (event) => {
  const target = event.detail?.target;
  if (!target || !pendingFocusRestore) return;

  const expectedId = `list-${pendingFocusRestore.tab}`;
  if (target.id === expectedId || target.querySelector?.(`#${expectedId}`)) {
    const input = document.querySelector(`#${expectedId} input[name="q"]`);
    if (input) {
      input.focus();
      const len = input.value.length;
      const start = Math.min(pendingFocusRestore.selectionStart, len);
      const end = Math.min(pendingFocusRestore.selectionEnd, len);
      try {
        input.setSelectionRange(start, end);
      } catch (_) {}
    }
    pendingFocusRestore = null;
  }
});

document.body.addEventListener("htmx:afterRequest", (event) => {
  const loader = document.getElementById(`list-loader-${currentTab}`);
  if (loader) loader.classList.remove("htmx-request");
});

document.body.addEventListener("listsUpdated", () => {
  const activeCard = document.querySelector("#active-list-container .saved-list-card");
  const q = activeCard ? (activeCard.dataset.q || "") : currentListQuery;
  currentListQuery = q;
  htmx.ajax(
    "GET",
    `/lists?tab=${encodeURIComponent(currentTab)}&page=1&q=${encodeURIComponent(q)}`,
    { target: "#active-list-container", swap: "innerHTML" }
  );
});

function showModalStatus(elId, message, isError = false) {
  const el = document.getElementById(elId);
  if (!el) return;
  el.textContent = message;
  el.classList.toggle("is-error", isError);
  clearTimeout(el._timer);
  el._timer = setTimeout(() => {
    el.textContent = "";
    el.classList.remove("is-error");
  }, 2000);
}

function openReadingModalFromBtn(btn) {
  const d = btn.dataset;
  openReadingModal(d.id, d.title, d.tab || "reading");
}

async function openReadingModal(bookId, bookTitle, tabName = "reading") {
  document.getElementById("modal-book-title").textContent = bookTitle || "Book Progress";

  for (const id of ["detail-book-id", "general-note-book-id", "page-note-book-id"]) {
    document.getElementById(id).value = bookId;
  }
  for (const id of ["detail-tab", "general-note-tab", "page-note-tab"]) {
    document.getElementById(id).value = tabName;
  }

  document.getElementById("current-page").value = "";
  document.getElementById("online-site").value = "";
  document.getElementById("general-notes").value = "";
  document.getElementById("from-library").checked = false;
  document.getElementById("library-name").value = "";
  document.getElementById("library-location").value = "";
  document.getElementById("borrow-date").value = "";
  document.getElementById("return-date").value = "";
  document.querySelector('input[name="format"][value="physical"]').checked = true;
  toggleFormatFields();
  toggleLibraryFields();

  switchModalTab("details", document.querySelector('.modal-tab-btn[data-modal-tab="details"]'));

  const modal = document.getElementById("reading-modal");
  modal.classList.add("open");
  modal.setAttribute("aria-hidden", "false");

  const res = await fetch(`/reading/meta/${encodeURIComponent(tabName)}/${encodeURIComponent(bookId)}`);
  if (!res.ok) {
    document.getElementById("page-notes-list").innerHTML = '<p class="empty-list">Could not load saved data.</p>';
    return;
  }

  const data = await res.json();
  document.getElementById("current-page").value = data.current_page ?? "";
  document.getElementById("online-site").value = data.online_site || "";
  document.getElementById("general-notes").value = data.notes || "";

  const fmt = data.format === "online" ? "online" : "physical";
  document.querySelector(`input[name="format"][value="${fmt}"]`).checked = true;
  toggleFormatFields();

  const fromLib = Boolean(data.from_library);
  document.getElementById("from-library").checked = fromLib;
  document.getElementById("library-name").value = data.library_name || "";
  document.getElementById("library-location").value = data.library_location || "";
  document.getElementById("borrow-date").value = data.borrow_date || "";
  document.getElementById("return-date").value = data.return_date || "";
  toggleLibraryFields();

  const notesList = document.getElementById("page-notes-list");
  if (!data.page_notes || data.page_notes.length === 0) {
    notesList.innerHTML = '<p class="empty-list">No page notes yet.</p>';
  } else {
    notesList.innerHTML = data.page_notes.map(renderPageNoteHtml).join("");
    htmx.process(notesList);
  }
}

function closeReadingModal() {
  const modal = document.getElementById("reading-modal");
  modal.classList.remove("open");
  modal.setAttribute("aria-hidden", "true");
}

function switchModalTab(tabName, btnEl) {
  document.querySelectorAll(".modal-tab-btn").forEach((btn) => {
    btn.classList.toggle("active", btn === btnEl);
  });
  document.querySelectorAll(".modal-tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `modal-tab-${tabName}`);
  });
}

function toggleFormatFields() {
  const format = document.querySelector('input[name="format"]:checked').value;
  document.getElementById("online-fields").classList.toggle("hidden", format !== "online");
  document.getElementById("physical-fields").classList.toggle("hidden", format !== "physical");
}

function toggleLibraryFields() {
  const isLibrary = document.getElementById("from-library").checked;
  document.getElementById("library-fields").classList.toggle("hidden", !isLibrary);
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&")
    .replace(/</g, "<")
    .replace(/>/g, ">")
}

function renderPageNoteHtml(n) {
  const id = Number(n.id);
  const page = escapeHtml(n.page_number);
  const text = escapeHtml(n.note_text);
  return (
    `<div class="page-note-item" id="page-note-${id}" data-note-id="${id}" data-page="${page}" data-text="${text}">` +
    `<div class="page-note-content"><strong>Page ${page}:</strong> ${text}</div>` +
    `<div class="page-note-actions">` +
    `<button type="button" class="edit-btn" title="Edit note" onclick="startEditPageNote(${id})">🖍</button>` +
    `<button type="button" class="delete-btn" title="Delete note" ` +
    `hx-post="/reading/delete-page-note" ` +
    `hx-vals='{"note_id": ${id}}' ` +
    `hx-target="#page-note-${id}" ` +
    `hx-swap="outerHTML">×</button>` +
    `</div>` +
    `</div>`
  );
}

function startEditPageNote(noteId) {
  const item = document.getElementById(`page-note-${noteId}`);
  if (!item) return;

  const currentPage = item.dataset.page || "1";
  const currentText = item.dataset.text || "";

  item.innerHTML =
    `<form class="page-note-edit-form" onsubmit="submitEditPageNote(event, ${noteId})">` +
    `<div class="input-wrapper">` +
    `<input type="number" name="page_number" min="1" value="${escapeHtml(currentPage)}" required />` +
    `<textarea name="note_text" rows="2" required>${escapeHtml(currentText)}</textarea>` +
    `</div>` +
    `<div class="page-note-actions">` +
    `<button type="submit">Save</button>` +
    `<button type="button" class="btn-secondary" onclick="cancelEditPageNote(${noteId})">Cancel</button>` +
    `</div>` +
    `</form>`;
}

function cancelEditPageNote(noteId) {
  const item = document.getElementById(`page-note-${noteId}`);
  if (!item) return;

  item.outerHTML = renderPageNoteHtml({
    id: noteId,
    page_number: item.dataset.page || "",
    note_text: item.dataset.text || "",
  });
  const updated = document.getElementById(`page-note-${noteId}`);
  if (updated) htmx.process(updated);
}

async function submitEditPageNote(event, noteId) {
  event.preventDefault();
  const form = event.target;
  const formData = new FormData(form);
  formData.append("note_id", String(noteId));

  const res = await fetch("/reading/edit-page-note", {
    method: "POST",
    body: formData,
  });
  if (!res.ok) return;

  const html = await res.text();
  const item = document.getElementById(`page-note-${noteId}`);
  if (!item) return;

  item.outerHTML = html;
  const updated = document.getElementById(`page-note-${noteId}`);
  if (updated) htmx.process(updated);
}

document.getElementById("reading-modal").addEventListener("click", (e) => {
  if (e.target.id === "reading-modal") closeReadingModal();
});