const state = { user: null, documents: [], guides: [], page: "overview", authMode: "login", toastTimer: null };
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (options.body && !(options.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const response = await fetch(path, { ...options, headers, credentials: "same-origin" });
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
  return data;
}

function showToast(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.add("visible");
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => toast.classList.remove("visible"), 3000);
}

function setAuthMode(mode) {
  state.authMode = mode;
  $$(".auth-tab").forEach(button => button.classList.toggle("active", button.dataset.authMode === mode));
  $("#auth-title").textContent = mode === "login" ? "Welcome back" : "Make this space yours";
  $("#auth-copy").textContent = mode === "login" ? "Sign in to return to your study space." : "Create an account to keep your materials together.";
  $("#auth-submit").textContent = mode === "login" ? "Sign in" : "Create account";
  $("#auth-form [name=password]").autocomplete = mode === "login" ? "current-password" : "new-password";
  $("#auth-error").textContent = "";
}

async function boot() {
  try {
    state.user = await api("/api/v1/auth/me");
    showApp();
    await refreshWorkspace();
  } catch {
    showAuth();
  }
}

function showAuth() {
  $("#app-view").hidden = true;
  $("#auth-view").hidden = false;
  $("#auth-form [name=email]").focus({ preventScroll: true });
}

function showApp() {
  $("#auth-view").hidden = true;
  $("#app-view").hidden = false;
  $("#user-email").textContent = state.user.email;
  $("#user-avatar").textContent = (state.user.email || "A").charAt(0).toUpperCase();
  $("#today-label").textContent = new Intl.DateTimeFormat(undefined, { weekday: "long", month: "long", day: "numeric" }).format(new Date()).toUpperCase();
}

async function refreshWorkspace() {
  const [documents, guides, overview] = await Promise.all([
    api("/api/v1/documents"),
    api("/api/v1/learning/guides"),
    api("/api/v1/learning/overview"),
  ]);
  state.documents = documents;
  state.guides = guides;
  renderDocuments();
  renderGuides();
  renderOverview(overview.stats);
}

function formatDate(value) {
  if (!value) return "Just added";
  const date = new Date(value);
  if (Number.isNaN(date.valueOf())) return "Just added";
  return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" }).format(date);
}

function formatSize(value) {
  if (!value) return "0 KB";
  return value > 1024 * 1024 ? `${(value / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(value / 1024))} KB`;
}

function fileExtension(document) {
  const ext = (document.filename || "file").split(".").pop().toLowerCase();
  return ext.slice(0, 4);
}

function statusLabel(status) {
  return ({ processed: "Ready to study", partial: "Partially processed", failed: "Needs attention", uploaded: "Processing needed" })[status] || status || "Uploaded";
}

function renderOverview(stats) {
  $("#stat-documents").textContent = stats.documents ?? 0;
  $("#stat-guides").textContent = stats.study_guides ?? 0;
  $("#stat-score").textContent = stats.average_quiz_score == null ? "—" : `${Math.round(stats.average_quiz_score)}%`;
  const recent = state.documents.slice(0, 3);
  $("#overview-empty").hidden = recent.length > 0;
  const container = $("#recent-documents");
  container.replaceChildren(...recent.map(document => makeDocumentCard(document, true)));
}

function renderDocuments() {
  $("#document-count").textContent = `${state.documents.length} ${state.documents.length === 1 ? "material" : "materials"}`;
  $("#library-empty").hidden = state.documents.length > 0;
  const list = $("#library-documents");
  list.replaceChildren(...state.documents.map(document => makeLibraryRow(document)));
  const processed = state.documents.filter(doc => ["processed", "partial"].includes(doc.status));
  const scope = $("#tutor-scope");
  const selected = scope.value;
  const options = [new Option("All processed documents", "")];
  processed.forEach(doc => options.push(new Option(doc.filename, doc.id)));
  scope.replaceChildren(...options);
  if (processed.some(doc => doc.id === selected)) scope.value = selected;
  const studySelect = $("#study-document");
  const studyOptions = [new Option("Select a processed document", "")];
  processed.forEach(doc => studyOptions.push(new Option(doc.filename, doc.id)));
  studySelect.replaceChildren(...studyOptions);
}

function makeDocumentCard(doc, compact = false) {
  const card = document.createElement("article");
  card.className = "doc-card";
  const top = document.createElement("div");
  top.className = "doc-card-top";
  const kind = document.createElement("span");
  kind.className = `file-kind ${fileExtension(doc)}`;
  kind.textContent = fileExtension(doc).toUpperCase();
  const status = document.createElement("span");
  status.className = `doc-status ${doc.status || ""}`;
  status.textContent = statusLabel(doc.status);
  top.append(kind, status);
  const name = document.createElement("p");
  name.className = "doc-name";
  name.textContent = doc.filename;
  name.title = doc.filename;
  const meta = document.createElement("div");
  meta.className = "doc-meta";
  const size = document.createElement("span");
  size.textContent = formatSize(doc.file_size);
  const date = document.createElement("span");
  date.textContent = formatDate(doc.processed_at || doc.created_at);
  meta.append(size, date);
  card.append(top, name, meta);
  if (!compact && ["uploaded", "failed"].includes(doc.status)) {
    const actions = document.createElement("div");
    actions.className = "doc-actions";
    const process = document.createElement("button");
    process.className = "button button-secondary";
    process.textContent = "Process document";
    process.addEventListener("click", event => { event.stopPropagation(); processDocument(doc.id, process); });
    actions.append(process);
    card.append(actions);
  }
  card.addEventListener("click", () => openDocument(doc));
  return card;
}

function makeLibraryRow(doc) {
  const row = document.createElement("article");
  row.className = "library-row";
  const kind = document.createElement("span");
  kind.className = `file-kind ${fileExtension(doc)}`;
  kind.textContent = fileExtension(doc).toUpperCase();
  const info = document.createElement("div");
  info.className = "library-row-info";
  const name = document.createElement("p");
  name.className = "doc-name";
  name.textContent = doc.filename;
  const meta = document.createElement("div");
  meta.className = "doc-meta";
  meta.textContent = `${statusLabel(doc.status)} · ${formatSize(doc.file_size)} · ${formatDate(doc.created_at)}`;
  info.append(name, meta);
  const status = document.createElement("span");
  status.className = `doc-status ${doc.status || ""}`;
  status.textContent = statusLabel(doc.status);
  row.append(kind, info, status);
  if (["uploaded", "failed"].includes(doc.status)) {
    const button = document.createElement("button");
    button.className = "button button-secondary";
    button.textContent = "Process";
    button.addEventListener("click", () => processDocument(doc.id, button));
    row.append(button);
  } else if (["processed", "partial"].includes(doc.status)) {
    const button = document.createElement("button");
    button.className = "button button-secondary";
    button.textContent = "Open";
    button.addEventListener("click", () => openDocument(doc));
    row.append(button);
  }
  return row;
}

function showPage(page) {
  state.page = page;
  $$(".page").forEach(section => section.classList.toggle("active", section.id === `page-${page}`));
  $$(".nav-item").forEach(button => button.classList.toggle("active", button.dataset.page === page));
  window.scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
}

async function processDocument(id, button) {
  const oldText = button?.textContent;
  if (button) { button.disabled = true; button.textContent = "Preparing…"; }
  try {
    const result = await api(`/api/v1/documents/${encodeURIComponent(id)}/extract`, { method: "POST" });
    showToast(result.message || "Document processed.");
    await refreshWorkspace();
  } catch (error) {
    showToast(error.message);
    await refreshWorkspace().catch(() => {});
  } finally {
    if (button) { button.disabled = false; button.textContent = oldText; }
  }
}

async function openDocument(documentInfo) {
  try {
    const content = await api(`/api/v1/documents/${encodeURIComponent(documentInfo.id)}/content`);
    const backdrop = document.createElement("div");
    backdrop.className = "modal-backdrop";
    const dialog = document.createElement("section");
    dialog.className = "modal-card";
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    const header = document.createElement("div");
    header.className = "modal-header";
    const heading = document.createElement("div");
    const eyebrow = document.createElement("p");
    eyebrow.className = "eyebrow";
    eyebrow.textContent = `${content.document_type || "DOCUMENT"} · ${content.statistics?.total_characters || 0} CHARACTERS`;
    const title = document.createElement("h2");
    title.textContent = content.metadata?.title || documentInfo.filename;
    heading.append(eyebrow, title);
    const close = document.createElement("button");
    close.className = "modal-close";
    close.setAttribute("aria-label", "Close document preview");
    close.textContent = "×";
    close.addEventListener("click", () => backdrop.remove());
    header.append(heading, close);
    const body = document.createElement("div");
    body.className = "modal-content";
    const sections = content.structured_content?.sections || [];
    const pages = content.pages || [];
    const previews = sections.length ? sections.slice(0, 20).map(section => `${section.element_type || "Content"}${section.page_number ? ` · page ${section.page_number}` : ""}\n${section.text}`) : pages.slice(0, 12).map(page => `Page ${page.page_number}\n${page.text}`);
    body.textContent = previews.join("\n\n──────────\n\n") || "No text was found. This document may contain scanned or image-only content.";
    dialog.append(header, body);
    backdrop.append(dialog);
    backdrop.addEventListener("click", event => { if (event.target === backdrop) backdrop.remove(); });
    document.body.append(backdrop);
    close.focus();
  } catch (error) {
    showToast(error.message);
  }
}

async function handleUpload(file) {
  if (!file) return;
  const message = $("#upload-message");
  message.textContent = `Adding ${file.name}…`;
  const form = new FormData();
  form.append("file", file);
  try {
    const uploaded = await api("/api/v1/documents/upload", { method: "POST", body: form });
    message.textContent = `${file.name} added. Preparing it for search and study…`;
    showToast("Material added to your library.");
    await refreshWorkspace();
    const id = uploaded.document.document_id;
    const card = state.documents.find(item => item.id === id);
    if (card) await processDocument(id, null);
    message.textContent = "Your material is ready in the library.";
  } catch (error) {
    message.textContent = error.message;
    showToast(error.message);
  } finally {
    $("#file-input").value = "";
  }
}

function appendUserMessage(text) {
  const bubble = document.createElement("div");
  bubble.className = "user-message";
  bubble.textContent = text;
  $("#chat-messages").append(bubble);
  bubble.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function appendAssistantMessage(answer, citations = []) {
  const message = document.createElement("div");
  message.className = "assistant-message";
  const avatar = document.createElement("div");
  avatar.className = "assistant-avatar";
  avatar.textContent = "✳";
  const body = document.createElement("div");
  const label = document.createElement("strong");
  label.textContent = "Study assistant";
  const text = document.createElement("p");
  text.textContent = answer;
  body.append(label, text);
  if (citations.length) {
    const list = document.createElement("div");
    list.className = "citation-list";
    citations.forEach(citation => {
      const item = document.createElement("article");
      item.className = "citation";
      const source = document.createElement("div");
      source.className = "citation-source";
      source.textContent = `${citation.filename || "Your document"}${citation.page_number ? ` · page ${citation.page_number}` : ""}${citation.section ? ` · ${citation.section}` : ""}`;
      const excerpt = document.createElement("p");
      excerpt.textContent = citation.excerpt;
      item.append(source, excerpt);
      list.append(item);
    });
    body.append(list);
  }
  message.append(avatar, body);
  $("#chat-messages").append(message);
  message.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function renderGuides() {
  const list = $("#guide-list");
  list.replaceChildren(...state.guides.map(guide => {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "guide-list-item";
    const title = document.createElement("strong");
    title.textContent = guide.title;
    const meta = document.createElement("small");
    const doc = state.documents.find(item => item.id === guide.document_id);
    meta.textContent = `${guide.kind} · ${doc?.filename || "Study material"} · ${formatDate(guide.created_at)}`;
    card.append(title, meta);
    card.addEventListener("click", () => openGuide(guide.id));
    return card;
  }));
}

function renderSummaryOrQuestions(guide) {
  const result = $("#guide-result");
  result.hidden = false;
  $(".guide-intro").hidden = true;
  result.replaceChildren();
  const title = document.createElement("h2");
  title.textContent = guide.title;
  result.append(title);
  if (guide.kind === "summary") {
    (guide.summary || []).forEach(item => {
      const block = document.createElement("div");
      block.className = "summary-line";
      block.append(document.createTextNode(item.text));
      const tag = document.createElement("span");
      tag.className = "source-tag";
      tag.textContent = item.citation?.page_number ? `Page ${item.citation.page_number}` : item.section || "From your document";
      block.append(document.createElement("br"), tag);
      result.append(block);
    });
  } else {
    (guide.questions || []).forEach(item => {
      const block = document.createElement("article");
      block.className = "practice-question";
      const question = document.createElement("strong");
      question.textContent = `${item.marks} marks · ${item.question}`;
      const answer = document.createElement("p");
      answer.textContent = item.answer_guide;
      answer.hidden = true;
      const reveal = document.createElement("button");
      reveal.className = "text-button";
      reveal.textContent = "Show answer guide";
      reveal.addEventListener("click", () => { answer.hidden = !answer.hidden; reveal.textContent = answer.hidden ? "Show answer guide" : "Hide answer guide"; });
      block.append(question, document.createElement("br"), reveal, answer);
      result.append(block);
    });
  }
}

function renderQuiz(guide) {
  const result = $("#guide-result");
  result.hidden = false;
  $(".guide-intro").hidden = true;
  result.replaceChildren();
  const title = document.createElement("h2");
  title.textContent = guide.title || "Quick knowledge check";
  const form = document.createElement("form");
  form.className = "quiz-form";
  (guide.questions || []).forEach((question, index) => {
    const fieldset = document.createElement("fieldset");
    fieldset.className = "quiz-question";
    const legend = document.createElement("legend");
    legend.textContent = `${index + 1}. ${question.prompt}`;
    fieldset.append(legend);
    (question.options || []).forEach(option => {
      const label = document.createElement("label");
      label.className = "quiz-option";
      const radio = document.createElement("input");
      radio.type = "radio";
      radio.name = question.id;
      radio.value = option;
      radio.required = true;
      label.append(radio, document.createTextNode(option));
      fieldset.append(label);
    });
    form.append(fieldset);
  });
  const submit = document.createElement("button");
  submit.className = "button button-primary";
  submit.textContent = "Check my answers";
  form.append(submit);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const answers = {};
    guide.questions.forEach(question => {
      const selected = form.querySelector(`input[name="${CSS.escape(question.id)}"]:checked`);
      if (selected) answers[question.id] = selected.value;
    });
    try {
      const grading = await api(`/api/v1/learning/quizzes/${encodeURIComponent(guide.id)}/submit`, { method: "POST", body: JSON.stringify({ answers }) });
      const score = document.createElement("div");
      score.className = "quiz-results";
      score.textContent = `You got ${grading.correct} of ${grading.total} · ${grading.score}%`;
      form.append(score);
      form.querySelectorAll("input,button").forEach(input => { input.disabled = true; });
      showToast("Your result has been saved.");
      await refreshWorkspace();
    } catch (error) { showToast(error.message); }
  });
  result.append(title, form);
}

async function openGuide(id) {
  try {
    const guide = await api(`/api/v1/learning/guides/${encodeURIComponent(id)}`);
    if (guide.kind === "quiz") renderQuiz(guide);
    else renderSummaryOrQuestions(guide);
    showPage("study");
    $("#guide-result").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) { showToast(error.message); }
}

async function createStudyTool(tool, button) {
  const documentId = $("#study-document").value;
  const message = $("#study-message");
  if (!documentId) { message.textContent = "Choose a processed document first."; return; }
  message.textContent = "";
  button.disabled = true;
  try {
    const path = `/api/v1/learning/documents/${encodeURIComponent(documentId)}/${tool}`;
    const body = tool === "questions" ? JSON.stringify({ marks: [2, 5, 10] }) : tool === "quiz" ? JSON.stringify({ count: 5 }) : undefined;
    const guide = await api(path, { method: "POST", ...(body ? { body } : {}) });
    if (tool === "quiz") renderQuiz(guide);
    else renderSummaryOrQuestions(guide);
    await refreshWorkspace();
  } catch (error) { message.textContent = error.message; }
  finally { button.disabled = false; }
}

async function openTutorMessage(form) {
  const question = new FormData(form).get("question").trim();
  if (!question) return;
  appendUserMessage(question);
  form.reset();
  const scope = $("#tutor-scope").value;
  try {
    const response = await api("/api/v1/tutor/ask", { method: "POST", body: JSON.stringify({ question, document_ids: scope ? [scope] : null }) });
    appendAssistantMessage(response.answer, response.citations);
  } catch (error) { appendAssistantMessage(error.message); }
}

// Navigation and account access
$$('[data-page]').forEach(button => button.addEventListener("click", () => showPage(button.dataset.page)));
$$('[data-auth-mode]').forEach(button => button.addEventListener("click", () => setAuthMode(button.dataset.authMode)));

$("#auth-form").addEventListener("submit", async event => {
  event.preventDefault();
  const submit = $("#auth-submit");
  const data = Object.fromEntries(new FormData(event.currentTarget));
  submit.disabled = true;
  $("#auth-error").textContent = "";
  try {
    if (state.authMode === "register") await api("/api/v1/auth/register", { method: "POST", body: JSON.stringify(data) });
    state.user = await api("/api/v1/auth/login", { method: "POST", body: JSON.stringify(data) });
    showApp();
    await refreshWorkspace();
  } catch (error) { $("#auth-error").textContent = error.message; }
  finally { submit.disabled = false; }
});

$("#logout-button").addEventListener("click", async () => {
  try { await api("/api/v1/auth/logout", { method: "POST" }); } catch {}
  state.user = null;
  state.documents = [];
  showAuth();
});

// Uploads
$("#browse-files").addEventListener("click", () => $("#file-input").click());
$("#file-input").addEventListener("change", event => handleUpload(event.target.files[0]));
const dropZone = $("#drop-zone");
["dragenter", "dragover"].forEach(name => dropZone.addEventListener(name, event => { event.preventDefault(); dropZone.classList.add("dragover"); }));
["dragleave", "drop"].forEach(name => dropZone.addEventListener(name, event => { event.preventDefault(); dropZone.classList.remove("dragover"); }));
dropZone.addEventListener("drop", event => handleUpload(event.dataTransfer.files[0]));

// Tutor and learning tools
$("#tutor-form").addEventListener("submit", event => { event.preventDefault(); openTutorMessage(event.currentTarget); });
$$('[data-tool]').forEach(button => button.addEventListener("click", () => createStudyTool(button.dataset.tool, button)));

boot();
