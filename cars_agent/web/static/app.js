"use strict";

const $ = (id) => document.getElementById(id);
const state = { listing: null, chat: [] };

// ---- helpers -------------------------------------------------------------
async function api(path, body) {
  const opts = { headers: { "Content-Type": "application/json" } };
  if (body !== undefined) {
    opts.method = "POST";
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(path, opts);
  if (!res.ok) throw new Error((await res.text()) || res.statusText);
  return res.json();
}

function toast(text) {
  const el = $("toast");
  el.textContent = text;
  el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 1800);
}

function setStep(n) {
  document.querySelectorAll("#flow .step").forEach((s) => {
    s.classList.toggle("active", Number(s.dataset.step) <= n);
  });
}

function esc(s) {
  const d = document.createElement("div");
  d.textContent = s == null ? "" : String(s);
  return d.innerHTML;
}

// ---- step 1+2: search ----------------------------------------------------
function readCriteria() {
  const num = (id) => {
    const v = $(id).value.trim();
    return v === "" ? null : Number(v);
  };
  const str = (id) => {
    const v = $(id).value.trim();
    return v === "" ? null : v;
  };
  return {
    make: str("make"),
    model: str("model"),
    max_hand: num("max_hand"),
    max_mileage_km: num("max_mileage"),
    min_price: num("min_price"),
    max_price: num("max_price"),
    seller_type: str("seller_type"),
  };
}

function listingCard(l) {
  const badge =
    l.seller_type === "dealer"
      ? '<span class="badge dealer">סוחר</span>'
      : '<span class="badge private">מוכר פרטי</span>';
  return `
    <div class="listing" data-id="${esc(l.id)}">
      <div class="top">
        <div>
          <div class="title">${esc(l.make)} ${esc(l.model)} ${esc(l.year)} ${badge}</div>
          <div class="meta">יד ${esc(l.hand)} · ${l.mileage_km.toLocaleString()} ק"מ · ${esc(l.location || "")}</div>
        </div>
        <div class="price">${l.price.toLocaleString()} ₪</div>
      </div>
      <div class="desc">${esc(l.description || "")}</div>
      <button class="primary small vet-btn" data-id="${esc(l.id)}">בדוק רכב זה</button>
    </div>`;
}

async function doSearch() {
  setStep(2);
  $("results").innerHTML = '<div class="empty">מחפש...</div>';
  try {
    const listings = await api("/api/search", readCriteria());
    if (!listings.length) {
      $("results").innerHTML = '<div class="empty">לא נמצאו מודעות מתאימות. נסה לרכך את הקריטריונים.</div>';
      return;
    }
    $("results").innerHTML = listings.map(listingCard).join("");
    document.querySelectorAll(".vet-btn").forEach((b) =>
      b.addEventListener("click", () => doVet(b.dataset.id))
    );
  } catch (e) {
    $("results").innerHTML = `<div class="empty">שגיאה בחיפוש: ${esc(e.message)}</div>`;
  }
}

// ---- step 3-5: vet + contact --------------------------------------------
const VERDICT_LABEL = { good: "נראה מבטיח", caution: "אפשרי בזהירות", avoid: "מומלץ להימנע" };

async function doVet(id) {
  setStep(3);
  const [listing, report] = await Promise.all([
    api(`/api/listing/${id}`),
    api("/api/vet", { listing_id: id }),
  ]);
  state.listing = listing;
  $("vet-card").classList.remove("hidden");

  $("vet-head").innerHTML = `
    <div class="row">
      <span class="verdict ${report.verdict}">${VERDICT_LABEL[report.verdict]}</span>
      <strong>${esc(listing.make)} ${esc(listing.model)} ${esc(listing.year)}</strong>
      <span class="muted">${listing.price.toLocaleString()} ₪ · יד ${listing.hand} · ${listing.mileage_km.toLocaleString()} ק"מ</span>
    </div>
    <p class="muted">${esc(report.summary)}</p>`;

  $("vet-flags").innerHTML = report.flags.length
    ? report.flags
        .map(
          (f) => `<div class="flag ${f.severity}"><span class="dot"></span><span>${esc(f.message)}</span></div>`
        )
        .join("")
    : '<div class="muted">לא זוהו דגלים מיוחדים במודעה — עדיין מומלץ להוציא דוחות.</div>';

  $("vet-actions").innerHTML = report.action_items.map((a) => `<li>${esc(a)}</li>`).join("");

  // registry panel
  $("registry-text").textContent = listing.plate
    ? `מספר רישוי במודעה: ${listing.plate}`
    : "לא פורסם מספר רישוי — בקש אותו מהמוכר.";
  $("registry-btn").disabled = !listing.plate;

  $("draft-box").value = "";
  setStep(report.verdict === "avoid" ? 3 : 5);
  $("vet-card").scrollIntoView({ behavior: "smooth", block: "start" });
}

async function loadRegistry() {
  if (!state.listing || !state.listing.plate) return;
  $("registry-text").textContent = "טוען נתוני רישום...";
  try {
    const data = await api(`/api/registry/${encodeURIComponent(state.listing.plate)}`);
    if (data && data.found) {
      const f = data.fields || {};
      $("registry-text").textContent =
        `רישום רשמי: ${f.make || ""} ${f.model || ""} ${f.year || ""} · טסט אחרון: ${f.last_test || "—"}`;
    } else {
      $("registry-text").textContent = "לא נמצאה רשומה במאגר עבור מספר הרישוי הזה.";
    }
  } catch (e) {
    $("registry-text").textContent = "העשרה ממאגר משרד התחבורה אינה זמינה כרגע.";
  }
}

async function draft(kind) {
  if (!state.listing) return;
  setStep(5);
  try {
    const msg = await api("/api/draft", { listing_id: state.listing.id, kind });
    $("draft-box").value = msg.body;
  } catch (e) {
    toast("שגיאה בניסוח ההודעה");
  }
}

// ---- chat ----------------------------------------------------------------
function renderChat() {
  const log = $("chat-log");
  log.innerHTML = state.chat
    .map(
      (m) => `<div class="msg ${m.role}">
        <div class="who">${m.role === "user" ? "אתה" : "הסוכן"}</div>
        <div class="bubble">${esc(m.content)}</div></div>`
    )
    .join("");
  log.scrollTop = log.scrollHeight;
}

async function sendChat() {
  const input = $("chat-input");
  const text = input.value.trim();
  if (!text) return;
  state.chat.push({ role: "user", content: text });
  input.value = "";
  renderChat();
  try {
    const res = await api("/api/chat", { messages: state.chat });
    state.chat.push({ role: "assistant", content: res.reply });
    if (!res.available) $("chat-note").textContent = "מצב הדגמה — הסוכן החכם דורש מפתח API.";
    renderChat();
  } catch (e) {
    state.chat.push({ role: "assistant", content: "שגיאה: " + e.message });
    renderChat();
  }
}

// ---- wiring --------------------------------------------------------------
$("search-btn").addEventListener("click", doSearch);
$("registry-btn").addEventListener("click", loadRegistry);
$("draft-opening").addEventListener("click", () => draft("opening"));
$("draft-reports").addEventListener("click", () => draft("report_request"));
$("copy-draft").addEventListener("click", () => {
  const v = $("draft-box").value;
  if (v) navigator.clipboard.writeText(v).then(() => toast("ההודעה הועתקה"));
});
$("mark-sent").addEventListener("click", () => toast("ההודעה סומנה כנשלחה"));
$("chat-send").addEventListener("click", sendChat);
$("chat-input").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) sendChat();
});
