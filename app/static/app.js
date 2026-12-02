// Demo UI logic for the URL shortener. Calls the API on the same origin with fetch (no CORS, no build step).
"use strict";

const $ = (id) => document.getElementById(id);
const TOKEN_KEY = "token";
let currentEmail = "";

// Show an error (default) or success message in the message area.
function showMsg(text, ok = false) {
  const m = $("msg");
  m.textContent = text;
  m.className = "msg" + (ok ? " ok" : "");
  m.hidden = !text;
}

// Core API wrapper: adds Bearer token, maps errors to messages (Errors §4, R8 429, 401 session expiry).
async function api(method, path, body) {
  const headers = {};
  const token = sessionStorage.getItem(TOKEN_KEY);
  if (token) headers["Authorization"] = "Bearer " + token;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const res = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  if (res.ok) return res.status === 204 ? null : res.json();
  if (res.status === 429) {
    throw new Error("Too many requests, try again in " + (res.headers.get("Retry-After") || "?") + " s");
  }
  const data = await res.json().catch(() => ({}));
  const message = (data.error && data.error.message) || "Request failed (" + res.status + ")";
  if (res.status === 401 && token) {
    logout("Session expired");
    throw new Error("Session expired");
  }
  throw new Error(message);
}

// Switch between login screen and app screen based on token presence.
function render() {
  const loggedIn = !!sessionStorage.getItem(TOKEN_KEY);
  $("auth-screen").hidden = loggedIn;
  $("app-screen").hidden = !loggedIn;
  $("who").textContent = currentEmail || sessionStorage.getItem("email") || "";
}

// POST /auth/login (R2): store JWT in sessionStorage, then load links.
async function login(email, password) {
  const data = await api("POST", "/auth/login", { email, password });
  sessionStorage.setItem(TOKEN_KEY, data.access_token);
  sessionStorage.setItem("email", email);
  currentEmail = email;
  showMsg("");
  render();
  await loadLinks();
}

// POST /auth/register (R1) then auto-login (R2).
async function register(email, password) {
  await api("POST", "/auth/register", { email, password });
  await login(email, password);
}

// Log out (R2): clear the token and show the login form, optionally with a message.
function logout(message = "") {
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem("email");
  currentEmail = "";
  $("result").hidden = true;
  render();
  showMsg(message);
}

// POST /urls (R3): create a short link and show it with Copy/Open.
async function shorten(longUrl) {
  const link = await api("POST", "/urls", { long_url: longUrl });
  $("result-link").textContent = link.short_url;
  $("result-link").href = link.short_url;
  $("result").hidden = false;
  $("result-copy").onclick = () => copy(link.short_url);
  $("result-open").onclick = () => openShort(link.short_url);
  await loadLinks();
}

// R8 demo: fire requests until the per-user 429 (sequential, max 100), then show its message.
async function burst() {
  try {
    for (let i = 0; i < 100; i++) await api("GET", "/urls?limit=1");
    showMsg("No 429 after 100 requests", true);
  } catch (e) { showMsg(e.message); }
}

// GET /urls?limit=100 (R5): fill the "My links" table.
async function loadLinks() {
  const data = await api("GET", "/urls?limit=100");
  const body = $("links-body");
  body.innerHTML = "";
  data.items.forEach((link) => body.appendChild(renderRow(link)));
  $("empty").hidden = data.items.length > 0;
}

// Build one table row (R4 link, R5 view, R6 edit, R7 delete buttons).
function renderRow(link) {
  const tr = document.createElement("tr");
  const a = document.createElement("a");
  a.href = link.short_url; a.target = "_blank"; a.rel = "noopener"; a.textContent = link.short_url; // R4: 302 redirect
  const tdShort = document.createElement("td"); tdShort.appendChild(a);
  const tdLong = document.createElement("td"); tdLong.textContent = link.long_url;
  const tdCreated = document.createElement("td"); tdCreated.textContent = new Date(link.created_at).toLocaleString();
  const tdAct = document.createElement("td"); tdAct.className = "actions";
  tdAct.append(
    button("Copy", () => copy(link.short_url)),
    button("Edit", () => startEdit(link, tdLong, tdAct)),
    button("Delete", () => remove(link.code)),
  );
  tr.append(tdShort, tdLong, tdCreated, tdAct);
  return tr;
}

// Helper: small secondary button.
function button(label, onClick) {
  const b = document.createElement("button");
  b.type = "button"; b.className = "secondary"; b.textContent = label; b.onclick = onClick;
  return b;
}

// Edit mode (R6): swap long-URL cell for an input with Save/Cancel; Save calls update().
function startEdit(link, tdLong, tdAct) {
  const input = document.createElement("input");
  input.value = link.long_url;
  tdLong.textContent = ""; tdLong.appendChild(input);
  tdAct.textContent = "";
  tdAct.append(
    button("Save", () => update(link.code, input.value)),
    button("Cancel", () => loadLinks().catch(onError)),
  );
}

// PUT /urls/{code} (R6): change target, code stays the same.
async function update(code, longUrl) {
  try {
    await api("PUT", "/urls/" + encodeURIComponent(code), { long_url: longUrl });
    showMsg("");
    await loadLinks();
  } catch (e) { onError(e); }
}

// DELETE /urls/{code} (R7): confirm first, then refresh the list.
async function remove(code) {
  if (!confirm("Delete short link " + code + "?")) return;
  try {
    await api("DELETE", "/urls/" + encodeURIComponent(code));
    showMsg("");
    await loadLinks();
  } catch (e) { onError(e); }
}

// Open the short URL in a new tab (R4: server answers 302; after delete shows 404).
function openShort(url) {
  window.open(url, "_blank", "noopener");
}

// Copy text to the clipboard (falls back to a prompt if unavailable).
async function copy(text) {
  try { await navigator.clipboard.writeText(text); showMsg("Copied", true); }
  catch (e) { window.prompt("Copy this URL:", text); }
}

// Show any thrown error from the API in the message area.
function onError(e) {
  showMsg(e.message);
}

// Wire up forms and buttons, restore session if a token exists.
function init() {
  $("auth-form").addEventListener("submit", (e) => {
    e.preventDefault();
    login($("email").value, $("password").value).catch(onError);
  });
  $("register-btn").addEventListener("click", () => {
    if (!$("auth-form").reportValidity()) return;
    register($("email").value, $("password").value).catch(onError);
  });
  $("logout-btn").addEventListener("click", () => logout());
  $("shorten-form").addEventListener("submit", (e) => {
    e.preventDefault();
    showMsg("");
    shorten($("long-url").value).catch(onError);
  });
  $("burst-btn").addEventListener("click", () => burst());
  render();
  if (sessionStorage.getItem(TOKEN_KEY)) loadLinks().catch(onError);
}

init();
