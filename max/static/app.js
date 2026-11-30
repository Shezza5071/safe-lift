// Max front end - no build step. Hash routes: #/ , #/new , #/review/:id , #/users
const $ = (sel, el = document) => el.querySelector(sel);
const app = $("#app");
let ME = null, OPTS = null, pollTimer = null;

const LEVELS = ["elimination", "substitution", "isolation", "engineering", "administrative", "ppe"];
const LEVEL_LABEL = { none: "None", elimination: "Eliminate", substitution: "Substitute", isolation: "Isolate", engineering: "Engineering", administrative: "Admin", ppe: "PPE" };
const STATUS_LABEL = { processing: "Max is reviewing", pending_approval: "Awaiting supervisor", closed: "Closed", failed: "Failed", out_of_scope: "Out of scope" };
const DECISION_LABEL = { pending: "Awaiting decision", approved: "Approved", approved_with_changes: "Approved with changes", rejected: "Rejected" };
const RATING_LABEL = { adequate: "Adequate", needs_improvement: "Needs improvement", significant_gaps: "Significant gaps", critical_gaps: "Critical gaps", not_assessed: "Not assessed" };

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function fmtDate(iso) { try { return new Date(iso).toLocaleString("en-AU", { dateStyle: "medium", timeStyle: "short" }); } catch { return iso; } }

async function api(path, opts = {}) {
  const res = await fetch(path, { credentials: "same-origin", ...opts });
  if (res.status === 401 && path !== "/api/login") { ME = null; showLogin(); throw new Error("Please sign in"); }
  const body = res.headers.get("content-type")?.includes("json") ? await res.json() : await res.text();
  if (!res.ok) throw new Error(body?.detail || `Request failed (${res.status})`);
  return body;
}
const postJSON = (path, data) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });

// Downscale phone photos to JPEG so uploads are fast and always in a format Claude reads (handles HEIC where the browser can decode it).
async function prepareImage(file) {
  if (!file.type.startsWith("image/") || file.type === "image/gif") return file;
  try {
    const bmp = await createImageBitmap(file);
    const scale = Math.min(1, 2000 / Math.max(bmp.width, bmp.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bmp.width * scale); canvas.height = Math.round(bmp.height * scale);
    canvas.getContext("2d").drawImage(bmp, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise(r => canvas.toBlob(r, "image/jpeg", 0.85));
    const name = file.name.replace(/\.[^.]+$/, "") + ".jpg";
    return new File([blob], name || "photo.jpg", { type: "image/jpeg" });
  } catch { return file; }
}

// ---------- shell ----------
function setNav() {
  $("#nav").hidden = !ME;
  if (!ME) return;
  $("#whoami").textContent = `${ME.full_name} (${ME.role})`;
  $("#nav-users").hidden = ME.role !== "admin";
  $("#demo-banner").hidden = !OPTS?.demo_mode;
}
$("#logout").onclick = async () => { await api("/api/logout", { method: "POST" }); ME = null; location.hash = "#/"; showLogin(); };

function showLogin(msg = "") {
  setNav();
  app.innerHTML = `
    <div class="card login">
      <img src="krs-logo.png" alt="KRS Solutions">
      <h1 style="text-align:center">Sign in to Max</h1>
      <p class="muted" style="text-align:center">Your WHS advisor from KRS Solutions</p>
      ${msg ? `<div class="error">${esc(msg)}</div>` : ""}
      ${OPTS?.demo_mode ? `<p class="muted">Demo logins: <b>worker / worker</b>, <b>supervisor / supervisor</b>, <b>admin / admin</b></p>` : ""}
      <form id="login-form">
        <label for="u">Username</label><input id="u" type="text" autocomplete="username" required>
        <label for="p">Password</label><input id="p" type="password" autocomplete="current-password" required>
        <p><button class="btn btn-primary" style="width:100%">Sign in</button></p>
      </form>
    </div>`;
  $("#login-form").onsubmit = async e => {
    e.preventDefault();
    try {
      ME = await postJSON("/api/login", { username: $("#u").value, password: $("#p").value });
      route();
    } catch (err) { showLogin(err.message); }
  };
}

async function route() {
  clearTimeout(pollTimer);
  if (!ME) { try { ME = await api("/api/me"); } catch { return; } }
  setNav();
  const h = location.hash || "#/";
  try {
    if (h.startsWith("#/review/")) return await viewReview(+h.split("/")[2]);
    if (h === "#/new") return viewNew();
    if (h === "#/users") return await viewUsers();
    return await viewList();
  } catch (err) { app.innerHTML = `<div class="error">${esc(err.message)}</div>`; }
}
window.addEventListener("hashchange", route);

// ---------- list ----------
async function viewList() {
  const rows = await api("/api/reviews");
  const isSup = ME.role !== "worker";
  const pending = rows.filter(r => r.status === "pending_approval" && r.created_by !== ME.id);
  app.innerHTML = `
    <div class="card hero">
      <h1>G'day ${esc(ME.full_name.split(" ")[0])}, I'm Max.</h1>
      <p>Upload a SWMS, risk assessment, task hazard assessment, daily task plan, procedure or policy - or snap a photo of the job - and I'll check it against the WHS laws and codes for your state, then suggest safer controls using the hierarchy of control.</p>
      <a class="btn btn-ghost" style="background:#fff;color:var(--krs-purple)" href="#/new">Start a new review</a>
    </div>
    ${isSup ? `<div class="card"><h2>Waiting for your approval (${pending.length})</h2>${table(pending, "No reviews are waiting for you.")}</div>` : ""}
    <div class="card"><h2>${isSup ? "All reviews" : "My reviews"}</h2>${table(rows, "No reviews yet. Start one above.")}</div>
    <div class="card"><h3>Recent legislative and code updates Max checks for</h3>
      <ul>${OPTS.recent_updates.map(u => `<li>${esc(u)}</li>`).join("")}</ul>
      <p class="muted">Knowledge base last reviewed ${esc(OPTS.last_reviewed)}.</p></div>`;
}
function table(rows, empty) {
  if (!rows.length) return `<p class="muted">${empty}</p>`;
  return `<table class="list"><thead><tr><th>Document</th><th class="hide-sm">Type</th><th class="hide-sm">State</th><th>Status</th><th class="hide-sm">Uploaded</th></tr></thead><tbody>
    ${rows.map(r => `<tr>
      <td><a href="#/review/${r.id}">${esc(r.title)}</a>${r.demo ? ' <span class="pill d-pending">demo</span>' : ""}<br><span class="muted">${esc(r.created_by_name)}</span></td>
      <td class="hide-sm">${esc(docTypeName(r.doc_type))}</td><td class="hide-sm">${esc(r.jurisdiction)}</td>
      <td><span class="pill s-${r.status}">${STATUS_LABEL[r.status] || r.status}</span>
        ${r.rec_total ? `<br><span class="muted">${r.rec_total - r.rec_pending}/${r.rec_total} decided</span>` : ""}</td>
      <td class="hide-sm muted">${fmtDate(r.created_at)}</td></tr>`).join("")}
  </tbody></table>`;
}
const docTypeName = c => OPTS.doc_types.find(d => d.code === c)?.name || c;

// ---------- new review ----------
function viewNew() {
  let files = [];
  app.innerHTML = `
    <div class="card">
      <h1>New review</h1>
      <p class="muted">Max reviews against WHS legislation, approved codes of practice and the standards they reference for the state you pick. A supervisor then approves or rejects each recommendation.</p>
      <form id="new-form">
        <label for="title">Job or document name</label>
        <input id="title" type="text" required placeholder="e.g. SWMS - roof sheet replacement, Unit 4 Wingfield">
        <div class="grid">
          <div><label for="doc_type">Document type</label>
            <select id="doc_type" required>${OPTS.doc_types.map(d => `<option value="${d.code}">${esc(d.name)}</option>`).join("")}</select></div>
          <div><label for="jur">State or territory</label>
            <select id="jur" required>${OPTS.jurisdictions.map(j => `<option value="${j.code}" ${j.code === "SA" ? "selected" : ""}>${esc(j.name)}</option>`).join("")}</select></div>
        </div>
        <label for="industry">Industry <span class="hint">(optional)</span></label>
        <input id="industry" type="text" placeholder="e.g. Construction, Mining, Aged care, Utilities, Rail, Education">
        <label for="desc">What work is being done? <span class="hint">(helps Max focus - include site conditions, plant, crew size)</span></label>
        <textarea id="desc" placeholder="e.g. Two-person crew replacing 6 roof sheets from an EWP, warehouse operating below, forecast 34°C"></textarea>
        <label>Documents and photos <span class="hint">(PDF, Word, Excel, text or photos - up to ${OPTS.max_file_mb} MB each)</span></label>
        <div class="drop">
          <div class="row" style="justify-content:center">
            <label class="btn btn-primary" style="margin:0">Upload files
              <input id="pick" type="file" multiple hidden accept="${OPTS.allowed_extensions.join(",")},image/*"></label>
            <label class="btn btn-ghost" style="margin:0">Take a photo
              <input id="cam" type="file" accept="image/*" capture="environment" hidden></label>
          </div>
          <p class="muted">Photograph a paper SWMS or pre-start, or the work area, plant and controls in place.</p>
          <ul class="file-list" id="flist"></ul>
        </div>
        <div id="err"></div>
        <p class="row"><button id="submit" class="btn btn-primary">Send to Max for review</button><a href="#/" class="btn btn-ghost">Cancel</a></p>
      </form>
    </div>`;
  const render = () => {
    $("#flist").innerHTML = files.map((f, i) => `<li>${f.type.startsWith("image/") ? `<img src="${URL.createObjectURL(f)}" alt="">` : "📄"}
      <span class="spacer">${esc(f.name)} <span class="muted">(${(f.size / 1048576).toFixed(1)} MB)</span></span>
      <button type="button" class="btn btn-ghost" data-i="${i}">Remove</button></li>`).join("");
    $("#flist").querySelectorAll("button").forEach(b => b.onclick = () => { files.splice(+b.dataset.i, 1); render(); });
  };
  const add = async list => { for (const f of list) files.push(await prepareImage(f)); render(); };
  $("#pick").onchange = e => add(e.target.files);
  $("#cam").onchange = e => add(e.target.files);
  $("#new-form").onsubmit = async e => {
    e.preventDefault();
    if (!files.length) { $("#err").innerHTML = `<div class="error">Add at least one document or photo.</div>`; return; }
    const fd = new FormData();
    fd.append("title", $("#title").value); fd.append("doc_type", $("#doc_type").value); fd.append("jurisdiction", $("#jur").value);
    fd.append("industry", $("#industry").value); fd.append("work_description", $("#desc").value);
    files.forEach(f => fd.append("files", f, f.name));
    $("#submit").disabled = true; $("#submit").innerHTML = `<span class="spinner"></span> Uploading`;
    try {
      const r = await api("/api/reviews", { method: "POST", body: fd });
      location.hash = `#/review/${r.id}`;
    } catch (err) { $("#err").innerHTML = `<div class="error">${esc(err.message)}</div>`; $("#submit").disabled = false; $("#submit").textContent = "Send to Max for review"; }
  };
}

// ---------- review ----------
async function viewReview(id) {
  const data = await api(`/api/reviews/${id}`);
  const { review: rv, files, recommendations: recs, chat, audit } = data;
  const res = rv.result;
  const photos = files.filter(f => f.kind === "photo"), docs = files.filter(f => f.kind === "document");

  let body = "";
  if (rv.status === "processing") {
    body = `<div class="card"><div class="row"><span class="spinner"></span><h2 style="margin:0">Max is reviewing your documents</h2></div>
      <p class="muted">This usually takes one to three minutes for a detailed review. This page refreshes on its own.</p></div>`;
    pollTimer = setTimeout(() => route(), 5000);
  } else if (rv.status === "failed") {
    body = `<div class="card"><div class="error">${esc(rv.error)}</div><button class="btn btn-primary" id="retry">Try again</button></div>`;
  } else if (res) {
    body = summary(rv, res) + recsHTML(rv, recs) + extras(res);
  }

  app.innerHTML = `
    <div class="row no-print" style="margin-bottom:10px"><a href="#/">← All reviews</a><span class="spacer"></span>
      ${res ? `<button class="btn btn-ghost" onclick="window.print()">Print / save PDF</button>` : ""}</div>
    <div class="card">
      <div class="row"><h1 style="margin:0">${esc(rv.title)}</h1><span class="pill s-${rv.status}">${STATUS_LABEL[rv.status]}</span>
        ${rv.demo ? '<span class="pill d-pending">demo output</span>' : ""}</div>
      <p class="muted">${esc(docTypeName(rv.doc_type))} · ${esc(rv.jurisdiction)}${rv.industry ? " · " + esc(rv.industry) : ""} · uploaded by ${esc(rv.created_by_name)} on ${fmtDate(rv.created_at)}</p>
      ${rv.work_description ? `<p><strong>Work described:</strong> ${esc(rv.work_description)}</p>` : ""}
      <div class="thumbs">${docs.map(f => `<a href="/api/files/${f.id}" target="_blank">📄 ${esc(f.original_name)}</a>`).join("")}
        ${photos.map(f => `<a href="/api/files/${f.id}" target="_blank" title="${esc(f.original_name)}"><img src="/api/files/${f.id}" alt="${esc(f.original_name)}"></a>`).join("")}</div>
      ${rv.self_approval_blocked && rv.status === "pending_approval" ? `<p class="muted">You uploaded this review, so another supervisor needs to approve it.</p>` : ""}
    </div>
    <div class="layout">
      <div>${body}${auditHTML(audit)}</div>
      <aside class="card chat">${chatHTML(rv, chat)}</aside>
    </div>`;

  $("#retry")?.addEventListener("click", async () => { await api(`/api/reviews/${id}/retry`, { method: "POST" }); route(); });
  wireDecisions(rv);
  wireChat(rv);
}

function summary(rv, r) {
  if (!r.in_scope) return `<div class="card"><h2>Outside Max's scope</h2><p>${esc(r.scope_note)}</p>
    <p class="muted">Max reviews WHS procedures, policies, risk assessments, SWMS, task hazard assessments, daily task plans and photos of work.</p></div>`;
  return `<div class="card">
    <div class="row"><h2 style="margin:0">Summary</h2><span class="pill ${ratingClass(r.overall_rating)}">${RATING_LABEL[r.overall_rating] || r.overall_rating}</span></div>
    <p><strong>${esc(r.document_type_detected)}:</strong> ${esc(r.work_activity)}</p>
    <p>${esc(r.executive_summary)}</p>
    ${list("High risk activities", r.high_risk_activities)}
    ${list("What's done well", r.strengths)}
    ${r.applicable_requirements?.length ? `<h3>Requirements applied (${esc(r.jurisdiction_applied)})</h3><ul>${r.applicable_requirements.map(a =>
      `<li><strong>${esc(a.instrument)}</strong> ${esc(a.provision)} - ${esc(a.why_applicable)}</li>`).join("")}</ul>` : ""}
  </div>`;
}
const ratingClass = r => ({ adequate: "p-low", needs_improvement: "p-medium", significant_gaps: "p-high", critical_gaps: "p-critical" }[r] || "d-pending");
const list = (title, items) => items?.length ? `<h3>${esc(title)}</h3><ul>${items.map(i => `<li>${esc(i)}</li>`).join("")}</ul>` : "";

function ladder(cur, tgt) {
  return `<div class="ladder" aria-label="Hierarchy of control">${LEVELS.map(l =>
    `<span class="${l === tgt ? "tgt" : l === cur ? "cur" : ""}" title="${l === tgt ? "Recommended" : l === cur ? "Current" : ""}">${LEVEL_LABEL[l]}</span>`).join("")}</div>
    <div class="muted">Current control: <b>${LEVEL_LABEL[cur] || cur}</b> → Recommended: <b>${LEVEL_LABEL[tgt] || tgt}</b></div>`;
}

function recsHTML(rv, recs) {
  if (!recs.length) return rv.result?.in_scope ? `<div class="card"><h2>No recommendations</h2><p>Max found no gaps that need action.</p></div>` : "";
  const decided = recs.filter(r => r.status !== "pending").length;
  return `<h2>Recommendations <span class="muted">(${decided} of ${recs.length} decided)</span></h2>` + recs.map(rec => {
    const d = rec.data;
    return `<div class="card rec ${d.priority}" id="rec-${rec.id}">
      <div class="row"><span class="pill p-${d.priority}">${d.priority.toUpperCase()}</span><h3 style="margin:0">${esc(rec.ref)} · ${esc(d.title)}</h3>
        <span class="spacer"></span><span class="pill d-${rec.status}">${DECISION_LABEL[rec.status]}</span></div>
      <div class="worker-box"><strong>Why this matters:</strong> ${esc(d.worker_explanation)}</div>
      <p><strong>Finding:</strong> ${esc(d.finding)}</p>
      <p class="muted"><strong>Evidence:</strong> ${esc(d.evidence)}</p>
      ${ladder(d.current_control_level, d.recommended_control_level)}
      <p><strong>Max recommends:</strong> ${esc(d.recommendation)}</p>
      ${d.hierarchy_options?.length ? `<details ${d.priority === "critical" ? "open" : ""}><summary><strong>Options at each level of the hierarchy</strong></summary>
        <div class="hoc">${d.hierarchy_options.map(o => `<div class="hoc-step ${o.level === d.recommended_control_level ? "rec-level" : ""}">
          <span class="lvl">${LEVEL_LABEL[o.level] || o.level}</span><span>${esc(o.option)}<br><span class="muted">${esc(o.practicability_note)}</span></span></div>`).join("")}</div></details>` : ""}
      ${d.references?.length ? `<p class="refs"><strong>References:</strong> ${d.references.map(x =>
        `${esc(x.instrument)} ${esc(x.provision)} (${esc(x.jurisdiction)})${x.verify ? ' <span class="verify">- verify</span>' : ""}`).join("; ")}</p>` : ""}
      ${rec.status !== "pending" ? `<div class="decided"><strong>${DECISION_LABEL[rec.status]}</strong> by ${esc(rec.decided_by_name)} on ${fmtDate(rec.decided_at)}
        ${rec.supervisor_comment ? `<br>Supervisor comment: ${esc(rec.supervisor_comment)}` : ""}</div>` : ""}
      ${rv.can_decide ? decisionForm(rec) : ""}
    </div>`;
  }).join("");
}

function decisionForm(rec) {
  return `<div class="decision"><form data-rec="${rec.id}">
    <label for="c-${rec.id}">Supervisor comment <span class="hint">(required to reject - at least ${OPTS.min_rejection_comment} characters - or to approve with changes)</span></label>
    <textarea id="c-${rec.id}" placeholder="e.g. Approved. Edge protection booked for Tuesday - work not to start until installed.">${esc(rec.supervisor_comment || "")}</textarea>
    <div class="row" style="margin-top:8px">
      <button type="button" class="btn btn-ok" data-d="approved">Approve</button>
      <button type="button" class="btn btn-warn" data-d="approved_with_changes">Approve with changes</button>
      <button type="button" class="btn btn-bad" data-d="rejected">Reject</button>
    </div><div class="err"></div></form></div>`;
}

function wireDecisions(rv) {
  document.querySelectorAll("form[data-rec]").forEach(form => {
    form.querySelectorAll("button[data-d]").forEach(btn => btn.onclick = async () => {
      const decision = btn.dataset.d, comment = form.querySelector("textarea").value.trim();
      const err = form.querySelector(".err");
      if (decision === "rejected" && comment.length < OPTS.min_rejection_comment) {
        err.innerHTML = `<div class="error">Explain why you are rejecting this recommendation (at least ${OPTS.min_rejection_comment} characters) so the worker understands the decision.</div>`; return;
      }
      if (decision === "approved_with_changes" && !comment) { err.innerHTML = `<div class="error">Describe the changes you are approving.</div>`; return; }
      try { await postJSON(`/api/reviews/${rv.id}/recommendations/${form.dataset.rec}/decision`, { decision, comment }); route(); }
      catch (e) { err.innerHTML = `<div class="error">${esc(e.message)}</div>`; }
    });
  });
}

function extras(r) {
  if (!r.in_scope) return "";
  return `<div class="card">
    ${list("Photo observations", r.photo_observations)}
    ${list("Questions for the crew", r.questions_for_the_crew)}
    ${list("Legislative and code updates flagged", r.legislative_updates_flagged)}
    ${list("Limitations", r.limitations)}
  </div>`;
}

function auditHTML(audit) {
  if (!audit.length) return "";
  return `<details class="card"><summary><strong>Audit trail</strong> <span class="muted">(${audit.length} events)</span></summary>
    <table class="list"><tbody>${audit.map(a => {
      let detail = a.detail; try { const j = JSON.parse(a.detail); detail = Object.entries(j).filter(([, v]) => v !== null && v !== "").map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(", ") : v}`).join(" · "); } catch {}
      return `<tr><td class="muted">${fmtDate(a.created_at)}</td><td>${esc(a.action.replaceAll("_", " "))}<br><span class="muted">${esc(a.name || "Max")}</span></td><td class="muted">${esc(detail || "")}</td></tr>`;
    }).join("")}</tbody></table></details>`;
}

// ---------- chat ----------
function chatHTML(rv, chat) {
  const ready = !!rv.result;
  return `<h3>Ask Max</h3><p class="muted">Ask about any finding, what a control means, or attach a photo of the job for Max to look at.</p>
    <div class="chat-log" id="chat-log">${chat.length ? chat.map(m => msgHTML(m)).join("") : `<p class="muted">e.g. "Why isn't a harness enough for R1?" or "What counts as edge protection?"</p>`}</div>
    <form id="chat-form">
      <textarea id="chat-q" placeholder="${ready ? "Type your question" : "Available once the review is finished"}" ${ready ? "" : "disabled"} style="min-height:60px"></textarea>
      <div class="row">
        <label class="btn btn-ghost" style="margin:0">📷 Photo<input id="chat-photo" type="file" accept="image/*" capture="environment" hidden ${ready ? "" : "disabled"}></label>
        <span id="chat-att" class="muted spacer"></span>
        <button class="btn btn-primary" ${ready ? "" : "disabled"}>Send</button>
      </div>
    </form>`;
}
function msgHTML(m) {
  return `<div class="msg ${m.role}"><span class="meta">${m.role === "user" ? esc(m.name || "You") : "Max"} · ${fmtDate(m.created_at)}${m.attachment_file_id ? " · 📷 photo" : ""}</span>${esc(m.content)}</div>`;
}
function wireChat(rv) {
  const form = $("#chat-form"); if (!form) return;
  const log = $("#chat-log"); log.scrollTop = log.scrollHeight;
  let photo = null;
  $("#chat-photo").onchange = async e => { photo = e.target.files[0] ? await prepareImage(e.target.files[0]) : null; $("#chat-att").textContent = photo ? photo.name : ""; };
  form.onsubmit = async e => {
    e.preventDefault();
    const q = $("#chat-q").value.trim(); if (!q) return;
    const fd = new FormData(); fd.append("message", q); if (photo) fd.append("attachment", photo, photo.name);
    log.insertAdjacentHTML("beforeend", msgHTML({ role: "user", name: ME.full_name, content: q, created_at: new Date().toISOString(), attachment_file_id: photo ? 1 : null })
      + `<div class="msg assistant" id="typing"><span class="spinner"></span> Max is thinking</div>`);
    log.scrollTop = log.scrollHeight; $("#chat-q").value = ""; form.querySelector("button").disabled = true;
    try {
      const r = await api(`/api/reviews/${rv.id}/chat`, { method: "POST", body: fd });
      $("#typing").outerHTML = msgHTML({ role: "assistant", content: r.answer, created_at: new Date().toISOString() });
    } catch (err) { $("#typing").outerHTML = `<div class="error">${esc(err.message)}</div>`; }
    photo = null; $("#chat-att").textContent = ""; form.querySelector("button").disabled = false; log.scrollTop = log.scrollHeight;
  };
}

// ---------- users (admin) ----------
async function viewUsers() {
  const users = await api("/api/users");
  app.innerHTML = `<div class="card"><h1>Users</h1>
    <table class="list"><thead><tr><th>Name</th><th>Username</th><th>Role</th></tr></thead><tbody>
    ${users.map(u => `<tr><td>${esc(u.full_name)}</td><td>${esc(u.username)}</td><td>${esc(u.role)}</td></tr>`).join("")}</tbody></table></div>
    <div class="card"><h2>Add a user</h2><form id="uf">
      <div class="grid"><div><label for="fn">Full name</label><input id="fn" type="text" required></div>
      <div><label for="un">Username</label><input id="un" type="text" required></div>
      <div><label for="ro">Role</label><select id="ro"><option value="worker">Worker</option><option value="supervisor">Supervisor</option><option value="admin">Admin</option></select></div>
      <div><label for="pw">Temporary password</label><input id="pw" type="password" minlength="10" required></div></div>
      <div id="uerr"></div><p><button class="btn btn-primary">Add user</button></p></form></div>`;
  $("#uf").onsubmit = async e => {
    e.preventDefault();
    try { await postJSON("/api/users", { full_name: $("#fn").value, username: $("#un").value, role: $("#ro").value, password: $("#pw").value }); route(); }
    catch (err) { $("#uerr").innerHTML = `<div class="error">${esc(err.message)}</div>`; }
  };
}

// ---------- boot ----------
(async () => {
  OPTS = await api("/api/options");
  try { ME = await api("/api/me"); } catch { return; }
  route();
})();
