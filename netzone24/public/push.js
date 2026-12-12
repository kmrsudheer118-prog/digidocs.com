/* NETZONE push notifications (Firebase Cloud Messaging).
 * NZPush.token(vapidKey)                      -> asks permission, returns this phone's token (or null)
 * NZPush.enable({ vapidKey, alerts, ids, phone }) -> token saved with the shop (alerts = new SIM / products / phones) */
window.NZPush = (() => {
  const V = "10.14.1", API = window.NZ_API || "https://us-central1-netzone-da2c1.cloudfunctions.net";
  const load = src => new Promise((ok, bad) => { if (document.querySelector(`script[src="${src}"]`)) return ok(); const s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = bad; document.head.appendChild(s); });
  let msg = null;
  const supported = () => "Notification" in window && "serviceWorker" in navigator && "PushManager" in window;
  async function messaging() {
    if (msg) return msg;
    await load(`https://www.gstatic.com/firebasejs/${V}/firebase-app-compat.js`);
    await load(`https://www.gstatic.com/firebasejs/${V}/firebase-messaging-compat.js`);
    if (!firebase.apps.length) firebase.initializeApp(await (await fetch("/__/firebase/init.json")).json());
    msg = firebase.messaging();
    msg.onMessage(p => {   // app is open: show a small banner
      const n = (p && p.notification) || {}; const d = document.createElement("div");
      d.style.cssText = "position:fixed;left:12px;right:12px;top:12px;z-index:9999;background:#ffd23f;color:#2a0d52;border-radius:14px;padding:12px 14px;font:600 14px system-ui;box-shadow:0 8px 24px #0006;cursor:pointer";
      d.innerHTML = `<b style="display:block;font-size:15px"></b><span></span>`; d.querySelector("b").textContent = n.title || "NETZONE"; d.querySelector("span").textContent = n.body || "";
      const link = (p.fcmOptions && p.fcmOptions.link) || (p.data && p.data.link); d.onclick = () => { if (link) location.href = link; d.remove(); };
      document.body.appendChild(d); setTimeout(() => d.remove(), 9000);
      try { window.dispatchEvent(new CustomEvent("nzpush", { detail: p })); } catch {}
    });
    return msg;
  }
  async function token(vapidKey) {
    if (!supported() || !vapidKey) return null;
    const perm = Notification.permission === "granted" ? "granted" : await Notification.requestPermission();
    if (perm !== "granted") return null;
    const reg = (await navigator.serviceWorker.getRegistration("/")) || (await navigator.serviceWorker.register("/sw.js"));
    await navigator.serviceWorker.ready;
    const m = await messaging();
    const t = await m.getToken({ vapidKey, serviceWorkerRegistration: reg });
    try { localStorage.setItem("nzPushTok", t || ""); } catch {}
    return t || null;
  }
  async function enable({ vapidKey, alerts = true, ids = [], phone = "", profile = null, jobAlerts = true }) {
    const t = await token(vapidKey); if (!t) return null;
    await fetch(`${API}/shop`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "push", token: t, alerts, ids, phone, ...(profile ? { profile, jobAlerts } : {}) }) });
    if (profile) try { localStorage.setItem("nzJobPush", jobAlerts ? "1" : "0"); } catch {}
    try { localStorage.setItem("nzPushOn", alerts ? "1" : "0"); } catch {}
    return t;
  }
  const saved = () => { try { return localStorage.getItem("nzPushTok") || ""; } catch { return ""; } };
  return { supported, token, enable, saved, get on() { try { return localStorage.getItem("nzPushOn") === "1" && Notification.permission === "granted"; } catch { return false; } } };
})();
