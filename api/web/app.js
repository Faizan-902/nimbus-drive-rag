"use strict";
const $ = (id) => document.getElementById(id);
const paths = {
  chip: "M5 5h14v14H5zM9 9h6v6H9zM9 2v3m6-3v3m7 4h-3m3 6h-3M9 19v3m6-3v3M2 9h3m-3 6h3",
  moon: "M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10Z",
  sun: "M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0M12 1v2m0 18v2M1 12h2m18 0h2M4 4l1 1m14 14 1 1M4 20l1-1M19 5l1-1",

  history: "M3 10a9 9 0 1 1 1.5 7M3 4v6h6m3-3v6l4 2",
  down: "m6 9 6 6 6-6",
  edit: "M4 20l4-1L21 6l-3-3L5 16ZM15 6l3 3",

  panel: "M4 3h16q2 0 2 2v14q0 2-2 2H4q-2 0-2-2V5q0-2 2-2M9 3v18",
  close: "M6 6l12 12m0-12L6 18",
  plus: "M5 12h14M12 5v14",
  refresh:
    "M20 11a8 8 0 0 0-14-4L3 10m0-6v6h6m-5 3a8 8 0 0 0 14 4l3-3m0 6v-6h-6",
  help: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 5 2.3Q12 12.5 12 14m0 3h.01",
  info: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v5m0-9h.01",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  folder: "M2 7V5q0-2 2-2h5l3 3h8q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7h10",
  code: "M7 7l-5 5 5 5m10-10 5 5-5 5M14 4l-4 16",
  layers: "m12 3 10 5-10 5L2 8Zm-10 9 10 5 10-5M2 16l10 5 10-5",
  up: "M12 20V4m-7 7 7-7 7 7",
  arrow: "M5 19 18 6M6 6h12v12",
  shuffle:
    "M3 6h3c5 0 7 12 12 12h3m-3-3 3 3-3 3M3 18h3q2 0 4-3m4-6q2-3 4-3h3m-3-3 3 3-3 3",
  refund: "M3 7v6h6m-6 0 4-5q2-2 5-2h2a7 7 0 0 1 0 14h-4",
  book: "M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14",
  laptop: "M4 16V5h16v11M2 16h20l-1 3H3Z",
  calendar: "M3 5h18v16H3ZM7 3v4m10-4v4M3 10h18M8 15h2m4 0h2",
  shield: "M12 2 4 5v6q0 7 8 11 8-4 8-11V5Zm-4 9 3 3 5-5",
  truck:
    "M2 17V5h13v12h-5M15 9h4l3 4v4h-2M9 18a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0m11 0a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0",
  copy: "M8 8h13v13H8ZM4 16H3V3h13v1",
};
function node(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
function icon(key) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svg.namespaceURI, "path");
  for (const [k, v] of Object.entries({
    d: paths[key],
    fill: "none",
    stroke: "currentColor",
    "stroke-width": "1.8",
    "stroke-linecap": "round",
    "stroke-linejoin": "round",
  }))
    path.setAttribute(k, v);
  svg.append(path);
  return svg;
}
function fileIcon(name) {
  const pdf = /\.pdf$/i.test(name),
    txt = /\.txt$/i.test(name);
  const svg = icon("book");
  svg.innerHTML =
    '<path fill="' +
    (pdf ? "#eb5863" : txt ? "#8490a9" : "#5082ee") +
    '" d="M5 0h9l7 7v15q0 2-2 2H5q-2 0-2-2V2q0-2 2-2"/><path fill="#fff8" d="M14 0v7h7"/>' +
    (pdf
      ? '<text x="12" y="18" fill="white" font-weight="700" text-anchor="middle" font-size="7.5">PDF</text>'
      : '<path d="M7 11h10M7 14h10M7 17h7" stroke="white" stroke-width="1.5"/>');
  return svg;
}
document
  .querySelectorAll("[data-icon]")
  .forEach((n) => n.prepend(icon(n.dataset.icon)));
const dialog = document.querySelector("dialog"),
  mobile = matchMedia("(max-width:860px)");
let library = { files: [], mode: "gdrive" },
  docs = [],
  selected = null,
  busy = false,
  syncing = false,
  timer,
  round = 0;
const pretty = (name) =>
  name.replace(/\.(pdf|txt|docx)$/i, "").replaceAll("_", " ");
const samples = [
  ["Refund_Policy", "refund", "", "What is our refund policy?"],
  [
    "Leave_Policy",
    "calendar",
    "green",
    "How many earned leaves does an intern get?",
  ],
  [
    "IT_Security_SOP",
    "laptop",
    "blue",
    "What should I do if I lose my laptop?",
  ],
  [
    "Employee_Handbook",
    "book",
    "orange",
    "What is the annual learning budget?",
  ],
  [
    "Compliance_Policy",
    "shield",
    "",
    "What are our company policies on compliance?",
  ],
  ["Supplier_Email", "truck", "green", "When are supplier deliveries?"],
  [
    "Travel_Expense_Policy",
    "folder",
    "blue",
    "What is the hotel limit for grade G7 in a Tier 2 city?",
  ],
  [
    "Vendor_Agreement",
    "calendar",
    "orange",
    "What are the payment terms with Kaveri Logistics?",
  ],
];
function notify(text, error = false, action) {
  clearTimeout(timer);
  const box = $("notice");
  box.hidden = false;
  box.textContent = text;
  box.className = error ? "error" : "";
  const b = node("button", action ? "Details" : "Dismiss");
  b.onclick = () => {
    box.hidden = true;
    action?.();
  };
  box.append(b);
  if (!error) timer = setTimeout(() => (box.hidden = true), 6500);
}
async function request(url, data) {
  let r;
  try {
    r = await fetch(
      url,
      data
        ? {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(data),
          }
        : { cache: "no-store" },
    );
  } catch {
    throw new Error(
      "Nimbus is unreachable. Check that the API is running and try again.",
    );
  }
  const result = await r.json().catch(() => null);
  if (!r.ok || !result)
    throw new Error(
      typeof result?.detail === "string"
        ? result.detail
        : "Request failed. Check your input and try again.",
    );
  return result;
}
function setTheme(dark) {
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  const button = $("theme");
  button.replaceChildren(icon(dark ? "sun" : "moon"));
  button.title = dark ? "Switch to light mode" : "Switch to dark mode";
  button.setAttribute("aria-label", button.title);
}
let dark = false;
try {
  dark = localStorage.getItem("nimbus-theme") === "dark";
} catch {}
setTheme(dark);
$("theme").onclick = () => {
  dark = !dark;
  setTheme(dark);
  try {
    localStorage.setItem("nimbus-theme", dark ? "dark" : "light");
  } catch {}
};
function drawer(open) {
  document.body.classList.toggle("open", open);
  $("shade").hidden = !open;
  $("menu").setAttribute("aria-expanded", open);
  $("sidebar").inert = !open;
  document.querySelector("main").inert = open;
  if (open) $("filter").focus();
}
$("menu").onclick = () => drawer(true);
$("closeMenu").onclick = $("shade").onclick = () => {
  drawer(false);
  $("menu").focus();
};
document.addEventListener("keydown", (e) => {
  if (
    e.key === "Escape" &&
    !dialog.open &&
    document.body.classList.contains("open")
  )
    $("closeMenu").click();
});
function show(title, ...items) {
  $("dialogTitle").textContent = title;
  $("details").replaceChildren(...items);
  if (!dialog.open) dialog.showModal();
}
$("close").onclick = () => dialog.close();
dialog.onclick = (e) => {
  const r = dialog.getBoundingClientRect();
  if (
    e.target === dialog &&
    (e.clientX < r.left ||
      e.clientX > r.right ||
      e.clientY < r.top ||
      e.clientY > r.bottom)
  )
    dialog.close();
};
function help() {
  show(
    "How to use Nimbus",
    ...($("orb").disabled
      ? []
      : [
          node(
            "p",
            "The orb responds to typing and spins while Nimbus works. Drag it or use the arrow keys to rotate it. Click or press Space to pause or resume.",
          ),
        ]),
    node("strong", "1. Update your library"),
    node(
      "p",
      library.mode === "gdrive"
        ? "Add a PDF, DOCX, Google Doc or text file to your Drive folder. Choose Sync Drive to pick up edits, additions and removals."
        : "Add a PDF, DOCX or text file to your configured folder, then choose Sync files.",
    ),
    node("strong", "2. Ask a question"),
    node(
      "p",
      "Use Documents to focus on one file, or search all documents. Enter sends your question. Shift + Enter adds a line.",
    ),
    node("strong", "3. Check the source"),
    node(
      "p",
      "Expand a citation to read the passage behind the answer. Each question stands alone. New question clears the answers. History keeps the last 15 prompts in this tab until you clear them or reload.",
    ),
  );
}
$("help").onclick = help;
const reasons = {
  empty: "No readable text",
  locked: "Password protected",
  invalid: "Damaged or unreadable",
  unsupported: "Unsupported file type",
};
function report() {
  const skipped = library.files.filter((f) => f.status !== "indexed");
  const items = [
    node(
      "p",
      docs.length + " documents · " + library.chunks + " searchable passages",
    ),
  ];
  if (library.synced_at)
    items.push(
      node("p", "Last sync on " + new Date(library.synced_at).toLocaleString()),
    );
  if (skipped.length)
    items.push(
      node("strong", "Skipped files"),
      ...skipped.map((f) =>
        node("p", f.path + " — " + (reasons[f.status] || f.status)),
      ),
    );
  if (library.folder_id) {
    const a = $("folder").cloneNode(true);
    a.removeAttribute("id");
    items.push(a);
  }
  show("Library details", ...items);
}
$("status").onclick = $("skips").onclick = $("all").onclick = report;
function choose(doc) {
  dialog.close();
  drawer(false);
  selected = doc;
  $("scopeLabel").textContent = doc ? pretty(doc.file_name) : "All documents";
  $("scope").classList.toggle("scoped", !!doc);
  $("scope").title = doc ? doc.path : "Choose documents";
  renderFiles();
  suggest();
  $("query").focus();
}
function fileButton(f, full = false) {
  const b = node("button", undefined, full ? "pick" : "file");
  b.append(f ? fileIcon(f.file_name) : icon("layers"));
  const title = node("span", f ? pretty(f.file_name) : "All documents");
  if (f && full) title.append(node("small", f.path));
  b.append(title);
  b.title = f ? f.path : "All documents";
  b.setAttribute("aria-pressed", selected?.doc_id === f?.doc_id);
  b.onclick = () =>
    choose(f && selected?.doc_id === f.doc_id && !full ? null : f);
  return b;
}
$("scope").onclick = () =>
  show(
    "Choose a source",
    fileButton(null, true),
    ...docs.map((f) => fileButton(f, true)),
  );
function renderFiles() {
  const q = $("filter").value.toLowerCase().trim();
  const files = docs.filter((f) =>
    (pretty(f.file_name) + " " + f.path).toLowerCase().includes(q),
  );
  $("files").replaceChildren(...files.map((f) => fileButton(f)));
  if (!files.length)
    $("files").append(
      node(
        "p",
        q ? "No matching documents." : "Sync your folder to add documents.",
        "muted",
      ),
    );
}
$("filter").oninput = renderFiles;
function suggest() {
  const pool = samples.filter(([k]) =>
    (selected ? [selected] : docs).some((f) => f.file_name.startsWith(k)),
  );
  $("examples").hidden = !$("thread").hidden || !pool.length;
  $("shuffle").hidden = pool.length <= 4;
  const cards = pool
    .slice(round % pool.length)
    .concat(pool.slice(0, round % pool.length))
    .slice(0, 4);
  $("cards").replaceChildren(
    ...cards.map(([, symbol, color, text]) => {
      const b = node("button", undefined, "card"),
        tile = node("span", undefined, "tile " + color);
      tile.append(icon(symbol));
      b.setAttribute("aria-label", text);
      b.append(tile, icon("arrow"), node("span", text, "prompt"));
      b.onclick = () => {
        if (!busy) {
          $("query").value = text;
          $("composer").requestSubmit();
        }
      };
      return b;
    }),
  );
}
$("shuffle").onclick = () => {
  round += 4;
  suggest();
};
function controls() {
  $("send").disabled = busy || syncing || !docs.length;
  $("sync").disabled = busy || syncing;
  $("sync").setAttribute("aria-busy", syncing);
  $("recent").disabled = busy || syncing;
  $("scope").disabled = busy || syncing;
  $("files").inert = busy || syncing;
  $("new").disabled = busy;

  $("query").disabled = busy;
  $("examples").inert = busy || syncing;
}
async function refresh() {
  library = await request("/library");
  docs = library.files.filter((f) => f.status === "indexed");
  const skipped = library.files.length - docs.length,
    drive = library.mode === "gdrive";
  $("folder").hidden = !library.folder_id;
  if (library.folder_id)
    $("folder").href =
      "https://drive.google.com/drive/folders/" +
      encodeURIComponent(library.folder_id);
  $("count").textContent = docs.length;
  const stamp = library.synced_at && new Date(library.synced_at);
  $("status").textContent = stamp
    ? "Synced " +
      (stamp.toDateString() === new Date().toDateString()
        ? stamp.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
        : stamp.toLocaleDateString())
    : docs.length + " indexed";
  $("status").classList.toggle("ready", !!docs.length);
  $("skips").hidden = !skipped;
  $("skips").replaceChildren(
    icon("info"),
    skipped + " skipped " + (skipped === 1 ? "file" : "files"),
  );
  $("intro").textContent = docs.length
    ? "Get answers with sources from " +
      docs.length +
      (drive ? " Google Drive" : " local") +
      (docs.length === 1 ? " file." : " files.")
    : "Sync your folder to start asking questions.";
  $("sync").replaceChildren(
    icon("refresh"),
    drive ? "Sync Drive" : "Sync files",
  );
  if (selected) {
    const match = docs.find((f) => f.doc_id === selected.doc_id);
    if (!match) $("query").value = "";
    choose(match || null);
  }
  renderFiles();
  suggest();
  controls();
}
$("sync").onclick = async () => {
  if (syncing || busy) return;
  syncing = true;
  controls();
  $("notice").hidden = true;
  $("sync").replaceChildren(icon("refresh"), "Syncing…");
  try {
    const r = await request("/sync-drive", {});
    await refresh();
    const skipped = Object.keys(r.skipped).length;
    const changes = r.indexed || r.removed || skipped;
    notify(
      changes
        ? `Sync complete. ${r.indexed} indexed, ${r.removed} removed, ${skipped} skipped.`
        : "Up to date. No documents changed.",
      false,
      report,
    );
  } catch (e) {
    notify(e.message, true);
  } finally {
    syncing = false;
    controls();
    $("sync").replaceChildren(
      icon("refresh"),
      library.mode === "gdrive" ? "Sync Drive" : "Sync files",
    );
  }
};
$("new").onclick = () => {
  restOrb();
  $("thread").replaceChildren();
  $("thread").hidden = true;
  $("hint").hidden = true;
  $("workspace").parentElement.classList.remove("chat");
  $("welcome").hidden = false;
  $("query").value = "";
  $("filter").value = "";
  size();
  choose(null);
  window.scrollTo(0, 0);
};

function size() {
  const q = $("query");
  q.style.height = "auto";
  q.style.height = q.scrollHeight + "px";
  $("length").textContent = q.value.length > 420 ? q.value.length + "/500" : "";
}
// Reuse one canvas and WebGL context across the home screen, draft and answer.
const orb = $("orb");
let typingTimer;
function restOrb() {
  clearTimeout(typingTimer);
  orb.inert = false;
  orb.dataset.state = "idle";
  if (orb.parentElement !== $("welcome")) $("welcome").prepend(orb);
}
function typingOrb() {
  if (busy) return;
  if (!$("query").value.trim()) return restOrb();
  if ($("welcome").hidden && !orb.closest("#composer")) {
    orb.inert = true;
    $("send").before(orb);
  }
  orb.dataset.state = "typing";
  clearTimeout(typingTimer);
  typingTimer = setTimeout(restOrb, 850);
}
$("query").oninput = () => {
  size();
  typingOrb();
};
$("query").onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    $("composer").requestSubmit();
  }
};
// A question can be reloaded for editing. Keep its exact scope and no answer data.
const recent = [];
if (!/Mac|iPhone|iPad/.test(navigator.platform))
  $("shortcut").textContent = "Ctrl K";
document.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k" && !dialog.open) {
    e.preventDefault();
    if (!busy) $("new").click();
  }
});
function editQuestion(query, scope) {
  if (busy || syncing) return;
  const file = docs.find((f) => f.doc_id === scope?.doc_id);
  if (scope && !file) {
    dialog.close();
    drawer(false);
    notify("This document is no longer indexed.", true);
    return;
  }
  choose(file || null);
  $("query").value = query;
  size();
  typingOrb();
  $("query").select();
  $("composer").scrollIntoView({ block: "nearest" });
}
$("recent").onclick = () => {
  const buttons = recent.map(({ query, scope }) => {
    const b = node("button", undefined, "pick");
    const t = node("span", query);
    t.append(node("small", scope ? pretty(scope.file_name) : "All documents"));
    b.append(icon("history"), t);
    b.onclick = () => editQuestion(query, scope);
    return b;
  });
  const clear = node("button", "Clear recent questions", "retry");
  clear.onclick = () => {
    recent.length = 0;
    dialog.close();
  };
  show(
    "Recent questions",
    node(
      "p",
      recent.length
        ? "Select a question to edit it. This list clears when you reload."
        : "Questions you ask in this tab will appear here until you reload.",
    ),
    ...buttons,
    ...(recent.length ? [clear] : []),
  );
};
function renderAnswer(reply, answer) {
  // Break labelled policy sections into paragraphs without accepting model HTML.
  const parts = answer.split(/(?<=[.!?])\s+(?=[A-Z][\w -]{1,30}: )/);
  if (parts.length < 2) {
    reply.textContent = answer;
    return;
  }
  reply.replaceChildren();
  for (const part of parts) {
    const line = node("span", undefined, "fact");
    const label = part.match(/^[A-Z][\w -]{1,30}: /)?.[0] || "";
    if (label) line.append(node("strong", label));
    line.append(part.slice(label.length));
    reply.append(line);
  }
}
function citation(e, answer) {
  const d = node("details");
  const summary = node("summary");
  summary.append(
    fileIcon(e.file_name),
    node("span", e.file_name),
    node("small", e.location),
    icon("down"),
  );
  const quote = node("blockquote");
  // Highlight overlapping quantities without altering the source text.
  const quantity =
    /\b\d[\d,]*(?:\.\d+)?(?: (?:working )?(?:days?|hours?|years?|percent|characters?|june))?\b/gi;
  const norm = (n) => n.toLowerCase().replaceAll(",", "");
  const numbers = new Set((answer.match(quantity) || []).map(norm));
  let cursor = 0;
  for (const match of e.chunk_text.matchAll(quantity)) {
    if (!numbers.has(norm(match[0]))) continue;
    quote.append(
      e.chunk_text.slice(cursor, match.index),
      node("mark", match[0]),
    );
    cursor = match.index + match[0].length;
  }
  quote.append(e.chunk_text.slice(cursor));
  d.append(summary, quote);
  if (e.source === "gdrive") {
    const a = node("a", "Open in Google Drive ↗");
    a.href = "https://drive.google.com/open?id=" + encodeURIComponent(e.doc_id);
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    d.append(a);
  }
  return d;
}
$("composer").onsubmit = async (event) => {
  event.preventDefault();
  const query = $("query").value.trim(),
    scope = selected;
  if (busy || syncing || !docs.length) return;
  if (!query) {
    $("query").focus();
    notify("Type a question first.", true);
    return;
  }
  busy = true;
  controls();
  $("notice").hidden = true;
  $("welcome").hidden = $("examples").hidden = true;
  $("thread").hidden = $("hint").hidden = false;
  document.querySelector("main").classList.add("chat");
  const turn = node("article", undefined, "turn"),
    head = node("div", "Nimbus", "replyTitle"),
    logo = node("img");
  logo.src = "/assets/logo.svg";
  logo.alt = "";
  clearTimeout(typingTimer);
  orb.inert = false;
  orb.dataset.state = "generating";
  head.prepend(orb);
  const reply = node("p", "Working on your answer…", "answer");
  reply.setAttribute("role", "status");
  reply.classList.add("loading");
  if (scope) turn.append(node("small", scope.path));
  turn.append(node("h2", query, "question"), head, reply);
  $("thread").append(turn);
  $("query").value = "";
  size();
  window.scrollTo(0, document.body.scrollHeight);
  try {
    const data = await request("/ask", { query, doc_id: scope?.doc_id });
    const prev = recent.findIndex(
      (r) => r.query === query && r.scope?.doc_id === scope?.doc_id,
    );
    if (prev >= 0) recent.splice(prev, 1);
    recent.unshift({ query, scope });
    if (recent.length > 15) recent.pop();
    const edit = node("button", undefined, "icon");
    edit.title = "Edit question";
    edit.setAttribute("aria-label", edit.title);
    edit.append(icon("edit"));
    edit.onclick = () => editQuestion(query, scope);
    head.append(edit);
    renderAnswer(reply, data.answer);
    if (data.evidence.length) {
      const copy = node("button", undefined, "icon");
      copy.append(icon("copy"));
      copy.title = "Copy answer";
      copy.setAttribute("aria-label", copy.title);
      copy.onclick = async () => {
        try {
          await navigator.clipboard.writeText(data.answer);
          notify("Answer copied.");
        } catch {
          notify("Select the answer text to copy it.", true);
        }
      };
      head.append(copy);
      turn.append(
        node(
          "div",
          data.evidence.length === 1 ? "Source" : "Sources",
          "sources",
        ),
        ...data.evidence.map((e) => citation(e, data.answer)),
      );
    } else
      turn.append(
        node(
          "p",
          scope
            ? "Try All documents or rephrase your question."
            : "Try different wording or sync recently added files.",
          "muted",
        ),
      );
  } catch (e) {
    reply.textContent = e.message;
    const retry = node("button", "Try again", "retry");
    retry.onclick = () => {
      if (!busy && !syncing) {
        const f = docs.find((d) => d.doc_id === scope?.doc_id);
        if (scope && !f)
          return notify("This document is no longer indexed.", true);
        choose(f || null);
        $("query").value = query;
        turn.remove();
        $("composer").requestSubmit();
      }
    };
    turn.append(retry);
  } finally {
    restOrb();
    head.prepend(logo);
    reply.classList.remove("loading");
    busy = false;
    controls();
    if (!mobile.matches && !dialog.open)
      $("query").focus({ preventScroll: true });
    window.scrollTo(
      0,
      Math.min(
        document.body.scrollHeight,
        turn.getBoundingClientRect().top + scrollY - 78,
      ),
    );
  }
};
controls();
drawer(false);
refresh().catch((e) => notify(e.message, true, () => location.reload()));
