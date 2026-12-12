/* NETZONE login – Google or mobile number (OTP). Shared by the website, My account page and admin.
 * Uses Firebase Authentication. Config comes from /__/firebase/init.json (served by Firebase Hosting). */
window.NZAuth = (() => {
  "use strict";
  const V = "10.14.1";
  let ready = null, user, failed = false, recaptcha = null, confirmRes = null, lang = "en";
  const T = {
    en: { title: "Login", welcome: "Welcome to NETZONE Print 👋", sub: "Login once – your orders are saved and you don't need to type your details again.", mob: "📱 Login with mobile number (OTP)", google: "Continue with Google", skip: "Skip for now",
      mobT: "📱 Mobile number", mobS: "We'll send a 6-digit OTP by SMS.", send: "Send OTP", sending: "Sending…", back: "← Back", otpT: "Enter OTP", sentTo: "Sent to", verify: "Verify & login", change: "← Change number",
      nameT: "Your name", nameS: "So we know whose print it is.", save: "Save & continue", eMob: "Enter a valid 10-digit mobile number.", eOtp: "Enter the 6-digit OTP.", eWrong: "Wrong OTP. Check and try again.", eExp: "OTP expired. Go back and send again.",
      eMany: "Too many tries. Please wait and try later.", eOff: "Mobile login is not switched on yet. Use Google.", eSend: "Could not send OTP. Try again.", eG: "Google login failed. Try mobile OTP.", eName: "Please enter your name." },
    te: { title: "లాగిన్", welcome: "NETZONE Print కి స్వాగతం 👋", sub: "ఒక్కసారి లాగిన్ అవ్వండి – మీ ఆర్డర్లు సేవ్ అవుతాయి, వివరాలు మళ్ళీ టైప్ చేయక్కర్లేదు.", mob: "📱 మొబైల్ నంబర్‌తో లాగిన్ (OTP)", google: "Google తో కొనసాగించండి", skip: "ఇప్పుడు వద్దు",
      mobT: "📱 మొబైల్ నంబర్", mobS: "SMS ద్వారా 6 అంకెల OTP పంపుతాం.", send: "OTP పంపండి", sending: "పంపుతున్నాం…", back: "← వెనక్కి", otpT: "OTP ఇవ్వండి", sentTo: "పంపింది:", verify: "వెరిఫై & లాగిన్", change: "← నంబర్ మార్చు",
      nameT: "మీ పేరు", nameS: "ప్రింట్ ఎవరిదో తెలియడానికి.", save: "సేవ్ చేసి కొనసాగించండి", eMob: "సరైన 10 అంకెల మొబైల్ నంబర్ ఇవ్వండి.", eOtp: "6 అంకెల OTP ఇవ్వండి.", eWrong: "OTP తప్పు. మళ్ళీ చూడండి.", eExp: "OTP గడువు ముగిసింది. మళ్ళీ పంపండి.",
      eMany: "చాలాసార్లు ప్రయత్నించారు. కాసేపు ఆగి ప్రయత్నించండి.", eOff: "మొబైల్ లాగిన్ ఇంకా ఆన్ కాలేదు. Google వాడండి.", eSend: "OTP పంపలేకపోయాం. మళ్ళీ ప్రయత్నించండి.", eG: "Google లాగిన్ ఫెయిల్ అయింది. మొబైల్ OTP ప్రయత్నించండి.", eName: "దయచేసి మీ పేరు ఇవ్వండి." },
    hi: { title: "लॉगिन", welcome: "NETZONE Print में आपका स्वागत है 👋", sub: "एक बार लॉगिन करें – आपके ऑर्डर सेव रहेंगे और विवरण दोबारा नहीं लिखने होंगे।", mob: "📱 मोबाइल नंबर से लॉगिन (OTP)", google: "Google से जारी रखें", skip: "अभी नहीं",
      mobT: "📱 मोबाइल नंबर", mobS: "हम SMS से 6 अंकों का OTP भेजेंगे।", send: "OTP भेजें", sending: "भेज रहे हैं…", back: "← वापस", otpT: "OTP डालें", sentTo: "भेजा गया:", verify: "वेरिफ़ाई & लॉगिन", change: "← नंबर बदलें",
      nameT: "आपका नाम", nameS: "ताकि पता रहे प्रिंट किसका है।", save: "सेव करके आगे बढ़ें", eMob: "सही 10 अंकों का मोबाइल नंबर डालें।", eOtp: "6 अंकों का OTP डालें।", eWrong: "OTP गलत है। दोबारा देखें।", eExp: "OTP की समय सीमा खत्म। फिर से भेजें।",
      eMany: "बहुत बार कोशिश हुई। थोड़ी देर बाद कोशिश करें।", eOff: "मोबाइल लॉगिन अभी चालू नहीं है। Google इस्तेमाल करें।", eSend: "OTP नहीं भेज पाए। फिर कोशिश करें।", eG: "Google लॉगिन विफल। मोबाइल OTP आज़माएँ।", eName: "कृपया अपना नाम लिखें।" }
  };
  const tr = k => (T[lang] && T[lang][k]) || T.en[k];
  const listeners = [];
  const load = src => new Promise((ok, bad) => { const s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = () => bad(Error("load " + src)); document.head.appendChild(s); });

  function init() {
    if (ready) return ready;
    ready = (async () => {
      try {
        await load(`https://www.gstatic.com/firebasejs/${V}/firebase-app-compat.js`);
        await load(`https://www.gstatic.com/firebasejs/${V}/firebase-auth-compat.js`);
        const r = await fetch("/__/firebase/init.json");
        if (!r.ok) throw Error("Firebase web app not registered");
        firebase.initializeApp(await r.json());
        await new Promise(res => firebase.auth().onAuthStateChanged(u => { user = u; listeners.forEach(f => { try { f(u); } catch (e) { console.error(e); } }); res(); }));
      } catch (e) { failed = true; user = null; console.warn("Login not available:", e.message); listeners.forEach(f => f(null)); throw e; }
    })();
    return ready;
  }

  async function google() {
    await init();
    const p = new firebase.auth.GoogleAuthProvider();
    p.setCustomParameters({ prompt: "select_account" });
    try { return (await firebase.auth().signInWithPopup(p)).user; }
    catch (e) {
      if (["auth/popup-blocked", "auth/operation-not-supported-in-this-environment", "auth/cancelled-popup-request"].includes(e.code)) return firebase.auth().signInWithRedirect(p);
      throw e;
    }
  }

  // ---------- login chooser (Google / mobile OTP) ----------
  const CSS = `#nzLogin{position:fixed;inset:0;z-index:99;background:#000b;display:flex;align-items:center;justify-content:center;padding:16px;font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,"Nirmala UI",Arial,sans-serif}
  #nzLogin .bx{background:#fff;color:#14161a;border-radius:20px;padding:22px;width:100%;max-width:380px;position:relative}
  #nzLogin h3{margin:0 0 4px;font-size:20px}#nzLogin p{margin:0 0 14px;color:#6b7280;font-size:13px}
  #nzLogin button{display:flex;align-items:center;justify-content:center;gap:8px;width:100%;padding:13px;margin-top:10px;border-radius:14px;border:0;font:inherit;font-weight:800;cursor:pointer}
  #nzLogin .g{background:#fff;border:2px solid #e6e8ec}#nzLogin .m{background:#5f259f;color:#fff}#nzLogin .x{position:absolute;top:8px;right:8px;width:38px;margin:0;padding:6px;background:#eef0f3;border-radius:50%}
  #nzLogin input{width:100%;padding:13px;border:2px solid #e6e8ec;border-radius:12px;font:inherit;font-size:18px;letter-spacing:1px;box-sizing:border-box}
  #nzLogin .ph{display:flex;gap:8px;align-items:center}#nzLogin .ph b{padding:13px 10px;background:#eef0f3;border-radius:12px}
  #nzLogin .err{color:#d92d20;font-weight:600;font-size:13px;margin-top:8px;min-height:18px}#nzLogin .lnk{background:none;color:#5f259f;font-weight:700;margin-top:4px}
  #nzLogin button:disabled{opacity:.5}`;
  function modal() {
    let m = document.getElementById("nzLogin");
    if (m) return m;
    const st = document.createElement("style"); st.textContent = CSS; document.head.appendChild(st);
    m = document.createElement("div"); m.id = "nzLogin"; document.body.appendChild(m);
    return m;
  }
  function showLogin(opts) {
    opts = opts || {};
    return new Promise(resolve => {
      const m = modal();
      const close = u => { m.remove(); if (recaptcha) { try { recaptcha.clear(); } catch {} recaptcha = null; } resolve(u || null); };
      const step1 = () => {
        m.innerHTML = `<div class="bx"><button class="x" id="nzX">✕</button><h3>${opts.welcome ? tr("welcome") : tr("title")}</h3><p>${tr("sub")}</p>
          <button class="m" id="nzMob">${tr("mob")}</button>
          <button class="g" id="nzG"><svg width="18" height="18" viewBox="0 0 48 48"><path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34.1 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z"/><path fill="#FF3D00" d="m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34.1 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/><path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z"/><path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z"/></svg> ${tr("google")}</button>
          ${opts.welcome ? `<button class="lnk" id="nzSkip">${tr("skip")}</button>` : ""}
          <div class="err" id="nzE"></div></div>`;
        m.querySelector("#nzX").onclick = () => close(null);
        const sk = m.querySelector("#nzSkip"); if (sk) sk.onclick = () => close(null);
        m.querySelector("#nzG").onclick = async () => { try { const u = await google(); if (u && !u.displayName) stepName(u); else close(u); } catch (e) { if (e.code !== "auth/popup-closed-by-user") m.querySelector("#nzE").textContent = tr("eG"); } };
        m.querySelector("#nzMob").onclick = step2;
      };
      const step2 = () => {
        m.innerHTML = `<div class="bx"><button class="x" id="nzX">✕</button><h3>${tr("mobT")}</h3><p>${tr("mobS")}</p>
          <div class="ph"><b>+91</b><input id="nzP" type="tel" inputmode="numeric" maxlength="10" placeholder="10-digit mobile" autocomplete="tel-national"></div>
          <button class="m" id="nzSend">${tr("send")}</button><div id="nzCap"></div><button class="lnk" id="nzBack">${tr("back")}</button><div class="err" id="nzE"></div></div>`;
        m.querySelector("#nzX").onclick = () => close(null);
        m.querySelector("#nzBack").onclick = step1;
        const inp = m.querySelector("#nzP"); inp.focus();
        m.querySelector("#nzSend").onclick = async () => {
          const e = m.querySelector("#nzE"), b = m.querySelector("#nzSend"), num = inp.value.replace(/\D/g, "").slice(-10);
          e.textContent = "";
          if (!/^[6-9]\d{9}$/.test(num)) { e.textContent = tr("eMob"); return; }
          b.disabled = true; b.textContent = tr("sending");
          try {
            await init();
            if (!recaptcha) recaptcha = new firebase.auth.RecaptchaVerifier("nzCap", { size: "invisible" });
            confirmRes = await firebase.auth().signInWithPhoneNumber("+91" + num, recaptcha);
            step3(num);
          } catch (err) {
            console.error(err); b.disabled = false; b.textContent = tr("send");
            e.textContent = err.code === "auth/too-many-requests" ? tr("eMany") : err.code === "auth/operation-not-allowed" ? tr("eOff") : tr("eSend");
            try { recaptcha.clear(); } catch {} recaptcha = null;
          }
        };
      };
      const step3 = num => {
        m.innerHTML = `<div class="bx"><button class="x" id="nzX">✕</button><h3>${tr("otpT")}</h3><p>${tr("sentTo")} +91 ${num}</p>
          <input id="nzO" type="tel" inputmode="numeric" maxlength="6" placeholder="6-digit OTP" autocomplete="one-time-code">
          <button class="m" id="nzV">${tr("verify")}</button><button class="lnk" id="nzBack">${tr("change")}</button><div class="err" id="nzE"></div></div>`;
        m.querySelector("#nzX").onclick = () => close(null);
        m.querySelector("#nzBack").onclick = step2;
        const o = m.querySelector("#nzO"); o.focus();
        const go = async () => {
          const e = m.querySelector("#nzE"), b = m.querySelector("#nzV");
          if (!/^\d{6}$/.test(o.value.trim())) { e.textContent = tr("eOtp"); return; }
          b.disabled = true;
          try { const u = (await confirmRes.confirm(o.value.trim())).user; if (u && !u.displayName) stepName(u); else close(u); }
          catch (err) { b.disabled = false; e.textContent = err.code === "auth/invalid-verification-code" ? tr("eWrong") : tr("eExp"); }
        };
        m.querySelector("#nzV").onclick = go;
        o.oninput = () => { if (/^\d{6}$/.test(o.value.trim())) go(); };
      };
      const stepName = u => {
        m.innerHTML = `<div class="bx"><h3>${tr("nameT")}</h3><p>${tr("nameS")}</p>
          <input id="nzN" maxlength="60" autocomplete="name" style="letter-spacing:0">
          <button class="m" id="nzS">${tr("save")}</button><div class="err" id="nzE"></div></div>`;
        const n = m.querySelector("#nzN"); n.focus();
        const go = async () => {
          const v = n.value.trim().replace(/\s+/g, " ");
          if (v.length < 2) { m.querySelector("#nzE").textContent = tr("eName"); return; }
          m.querySelector("#nzS").disabled = true;
          try { await u.updateProfile({ displayName: v }); await u.reload(); } catch (e) { console.warn(e); }
          close(firebase.auth().currentUser || u);
        };
        m.querySelector("#nzS").onclick = go; n.onkeydown = e => { if (e.key === "Enter") go(); };
      };
      step1();
    });
  }

  return {
    init, showLogin, google,
    setLang(l) { if (T[l]) lang = l; },
    login: google,                          // admin panel uses Google
    get available() { return !failed; },
    get user() { return user || null; },
    label(u) { u = u || user; if (!u) return ""; return (u.displayName || "").split(" ")[0] || (u.phoneNumber ? u.phoneNumber.replace("+91", "") : "") || (u.email || "").split("@")[0]; },
    onChange(f) { listeners.push(f); if (user !== undefined) f(user); },
    async logout() { await init(); await firebase.auth().signOut(); },
    async token() { try { await init(); } catch { return null; } const u = firebase.auth().currentUser; return u ? u.getIdToken() : null; }
  };
})();
