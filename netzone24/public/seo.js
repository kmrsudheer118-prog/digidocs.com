try { const r = new URLSearchParams(location.search).get("ref"); if (r && /^[A-Za-z0-9]{3,16}$/.test(r)) localStorage.setItem("nzRef", r.toUpperCase()); } catch (e) {}
// Page title / description / keywords that the shop sets in admin (🌐 SEO). Each page keeps its own good default if nothing is set.
(() => {
  const API = "https://us-central1-netzone-da2c1.cloudfunctions.net";
  const q = new URLSearchParams(location.search), path = location.pathname.replace(/\.html$/, "").replace(/\/index$/, "/") || "/";
  const keys = [q.get("s") && `${path}?s=${q.get("s")}`, q.get("m") && `${path}?m=${q.get("m")}`, q.get("c") && `${path}?c=${q.get("c")}`, path].filter(Boolean);
  const meta = (n, v) => { if (!v) return; let m = document.querySelector(`meta[name="${n}"]`); if (!m) { m = document.createElement("meta"); m.name = n; document.head.appendChild(m); } m.content = v; };
  fetch(`${API}/shop?seo=1`).then(r => r.json()).then(j => { const pg = j.pages || {}, p = keys.map(k => pg[k]).find(Boolean); if (!p) return;
    if (p.title) document.title = p.title; meta("description", p.desc); meta("keywords", p.keys); }).catch(() => {});
})();

// tell the shop when a page breaks on a customer's phone (admin → 🐞 Problems)
(() => {
  const API = "https://us-central1-netzone-da2c1.cloudfunctions.net"; let n = 0; const seen = new Set();
  const send = (msg, src, line) => { msg = String(msg || "").slice(0, 300); if (!msg || n >= 5 || seen.has(msg) || /Script error\.?$|ResizeObserver|extension/i.test(msg)) return; seen.add(msg); n++;
    try { fetch(`${API}/shop`, { method: "POST", keepalive: true, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "clientErr", msg, src: String(src || ""), line, page: location.pathname + location.search }) }).catch(() => {}); } catch {} };
  window.addEventListener("error", e => send(e.message, e.filename, e.lineno));
  window.addEventListener("unhandledrejection", e => send("Promise: " + ((e.reason && (e.reason.message || e.reason)) || ""), "", 0));
})();
