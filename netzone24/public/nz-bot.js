/* NETZONE help bot – free, rule based (no AI cost).
 * Answers from the shop's live settings (prices, timings, address, delivery) + FAQs the admin adds.
 * Questions it cannot answer are saved for the admin ("💬 Help bot" in admin) so new answers can be added. */
(() => {
  "use strict";
  if (window.__nzBot || /\/admin/.test(location.pathname)) return; window.__nzBot = 1;
  const API = "https://us-central1-netzone-da2c1.cloudfunctions.net";
  const te = () => { try { return localStorage.getItem("nzLang") === "te"; } catch { return false; } };
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const rs = p => "₹" + (Math.round(p) / 100).toLocaleString("en-IN", { maximumFractionDigits: 2 });
  const DAYS = { en: ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"], te: ["ఆదివారం", "సోమవారం", "మంగళవారం", "బుధవారం", "గురువారం", "శుక్రవారం", "శనివారం"] };
  const t12 = hm => { const [h, m] = String(hm || "").split(":").map(Number); if (isNaN(h)) return hm || ""; return `${(h % 12) || 12}${m ? ":" + String(m).padStart(2, "0") : ""} ${h < 12 ? "AM" : "PM"}`; };
  let ctx = null, ctxP = null;
  const load = () => ctxP || (ctxP = (async () => {
    try { const c = JSON.parse(sessionStorage.getItem("nzBotCtx") || "null"); if (c && Date.now() - c.at < 10 * 60e3) return (ctx = c); } catch {}
    const [cfg, bot] = await Promise.all([fetch(API + "/createOrder?config=1").then(r => r.json()).catch(() => ({})), fetch(API + "/shop?bot=1").then(r => r.json()).catch(() => ({}))]);
    ctx = { at: Date.now(), cfg: cfg.config || {}, svc: cfg.services || {}, bot: bot || {} };
    try { sessionStorage.setItem("nzBotCtx", JSON.stringify(ctx)); } catch {} return ctx; })());

  /* ---------- answers ---------- */
  const shop = () => (ctx && ctx.cfg.shop) || {}, phone = () => String((ctx && ctx.bot.wa) || shop().phone || "919966868377").replace(/\D/g, "");
  const call = () => { const p = phone(); return p.length > 10 ? "+" + p : p; };
  const wa = msg => `https://wa.me/${phone()}?text=${encodeURIComponent(msg || "Hi NETZONE")}`;
  const L = (href, en, tl) => ({ href, l: te() ? tl : en });
  const on = k => !ctx || !ctx.svc[k] || ctx.svc[k].on !== false;
  const INT = [
    { id: "print", k: "print xerox zerox printout prints copy copies page pages pdf rate rates price prices cost charge charges dhara entha enta ధర ప్రింట్ జిరాక్స్ ఎంత కాపీ పేజీ lamination spiral binding colour color", a: () => {
      const c = (ctx && ctx.cfg) || {}, r = c.rates || {}, sl = c.bwSlab || {}, T = te(); const bw = sl.on ? (T ? `మొదటి ${sl.upTo} పేజీలు ${rs(sl.first)}, తర్వాత ఒక్కో పేజీ ${rs(sl.extra)}` : `first ${sl.upTo} pages ${rs(sl.first)}, then ${rs(sl.extra)} per page`) : (r.bwSheet ? `${rs(r.bwSheet)} ${T ? "ఒక్కో షీట్" : "per sheet"}` : "");
      const rows = [bw && `🖨 B&W: ${bw}`, c.colorOn && r.colorSide && `🎨 ${T ? "కలర్" : "Colour"}: ${rs(r.colorSide)} ${T ? "ఒక్కో పేజీ" : "per page"}`, r.laminationSheet && `✨ ${T ? "లామినేషన్" : "Lamination"}: ${rs(r.laminationSheet)}`, r.spiralCopy && `📒 ${T ? "స్పైరల్ బైండింగ్" : "Spiral binding"}: ${rs(r.spiralCopy)}`].filter(Boolean);
      return { t: (T ? "ప్రింట్ ధరలు:\n" : "Print prices:\n") + rows.join("\n") + (T ? "\n\nఫైల్ అప్లోడ్ చేసి ఆన్‌లైన్ లో పే చేయండి – మీరు షాప్ కి వచ్చేసరికి ప్రింట్ రెడీ." : "\n\nUpload your file, pay online and collect the print ready at the shop."), b: [L("/", "🖨 Print now", "🖨 ఇప్పుడే ప్రింట్")] }; } },
    { id: "time", k: "time timing timings open close closed opening hours today sunday holiday leave eppudu eppatinunchi ఎప్పుడు సమయం టైమింగ్స్ తెరిచి మూసి ఆదివారం సెలవు", a: () => {
      const s = shop(), T = te(), cd = (s.closedDays || []).map(d => DAYS[T ? "te" : "en"][d]).join(", ");
      return { t: T ? `🕘 షాప్ టైమింగ్స్: ${t12(s.open || "09:00")} – ${t12(s.close || "21:00")}${cd ? `\nసెలవు: ${cd}` : "\nప్రతి రోజు తెరిచి ఉంటుంది"}${ctx && ctx.bot.timingNote ? "\n" + ctx.bot.timingNote : ""}\n\nఆన్‌లైన్ ఆర్డర్లు 24 గంటలూ ఇవ్వొచ్చు.`
        : `🕘 Shop timings: ${t12(s.open || "09:00")} – ${t12(s.close || "21:00")}${cd ? `\nClosed on: ${cd}` : "\nOpen all days"}${ctx && ctx.bot.timingNote ? "\n" + ctx.bot.timingNote : ""}\n\nYou can place online orders any time.` }; } },
    { id: "where", k: "address where location located map maps route direction shop near ekkada ekada ఎక్కడ అడ్రస్ చిరునామా లొకేషన్ దారి krishnalanka vijayawada", a: () => {
      const a = shop().address || "D.No: 41-23/1-38, Bramarambhapuram, Krishnalanka, Vijayawada – 520013";
      return { t: `📍 ${a}\n☎ ${call()}`, b: [L(`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent("NETZONE " + a)}`, "🗺 Open map", "🗺 మ్యాప్ లో చూడండి"), L(`tel:${call()}`, "📞 Call", "📞 కాల్")] }; } },
    { id: "track", k: "track tracking order status ready my order where is my request requests aipoyinda ayyinda ఆర్డర్ స్టేటస్ రెడీ అయ్యిందా ట్రాక్ application status", a: () => ({ t: te() ? "మీ ఆర్డర్ / అప్లికేషన్ స్టేటస్ ఇక్కడ చూడండి:" : "Check your order or application status here:", b: [L("/track.html", "📦 Track print order", "📦 ప్రింట్ ఆర్డర్"), L("/track.html#requests", "📬 My requests & applications", "📬 నా రిక్వెస్టులు & అప్లికేషన్లు")] }) },
    { id: "delivery", k: "delivery deliver courier home door send parcel ship shipping pampandi pampistara డెలివరీ కొరియర్ ఇంటికి పంపిస్తారా", a: () => {
      const d = (ctx && ctx.cfg.delivery) || {}, T = te(), rows = [];
      if (d.pickup && d.pickup.on) rows.push(`🏪 ${T ? "షాప్ లో తీసుకోవచ్చు – ఫ్రీ" : "Pickup at shop – free"}`);
      if (d.local && d.local.on) rows.push(`🛵 ${T ? "విజయవాడ సిటీ డెలివరీ" : "Vijayawada city delivery"}: ${rs(d.local.fee || 0)}${d.local.note ? " · " + d.local.note : ""}`);
      if (d.courier && d.courier.on) rows.push(`📦 ${T ? "కొరియర్ (ఇతర ఊళ్ళు)" : "Courier (other towns)"}${d.courier.note ? " · " + d.courier.note : ""}`);
      return { t: (T ? "డెలివరీ ఆప్షన్లు:\n" : "Delivery options:\n") + (rows.join("\n") || (T ? "షాప్ లో తీసుకోవచ్చు." : "Pickup at the shop.")), b: [L("/shipping.html", "Delivery policy", "డెలివరీ పాలసీ")] }; } },
    { id: "pay", k: "pay payment paid upi gpay phonepe paytm card online cash refund money debit failed deducted డబ్బు పేమెంట్ రీఫండ్ కట్ అయ్యింది", a: () => ({ t: te() ? "💳 UPI (GPay / PhonePe / Paytm), కార్డ్స్, నెట్ బ్యాంకింగ్ తో ఆన్‌లైన్ లో పే చేయొచ్చు (Razorpay – సేఫ్).\nడబ్బు కట్ అయ్యి ఆర్డర్ రాకపోతే 5–7 రోజుల్లో ఆటోగా వెనక్కి వస్తుంది, లేదా మాకు WhatsApp చేయండి." : "💳 Pay online by UPI (GPay / PhonePe / Paytm), cards or net banking (secure Razorpay).\nIf money was debited but the order did not come through, it is refunded automatically in 5–7 days – or WhatsApp us.", b: [L("/refund.html", "Refund policy", "రీఫండ్ పాలసీ"), L(wa("Hi NETZONE, payment problem:"), "💬 WhatsApp", "💬 WhatsApp")] }) },
    { id: "jobs", k: "software it developer tcs infosys wipro accenture cognizant fresher freshers off campus job jobs notification notifications govt government sarkari vacancy vacancies recruitment railway rrb ssc upsc appsc tspsc bank police army exam exams entrance eamcet eapcet jee neet cuet bitsat ఉద్యోగ ఉద్యోగాలు నోటిఫికేషన్ పరీక్ష", a: () => ({ t: te() ? "🔔 కొత్త ఉద్యోగ నోటిఫికేషన్లు & ఎంట్రన్స్ పరీక్షలు – మీ ప్రొఫైల్ ఇస్తే మీకు అర్హత ఉన్నవి ముందు చూపిస్తాం. అప్లై కూడా మేమే చేస్తాం." : "🔔 Latest job notifications & entrance exams – enter your profile and we show the ones you are eligible for. We can apply for you too.", b: [L("/job-notifications", "💼 Job notifications", "💼 ఉద్యోగ నోటిఫికేషన్లు"), L("/job-notifications?c=it", "💻 Software & IT jobs", "💻 సాఫ్ట్‌వేర్ & IT జాబ్స్"), L("/entrance-exams", "🎓 Entrance exams", "🎓 ఎంట్రన్స్ పరీక్షలు")] }) },
    { id: "apply", k: "apply application online certificate certificates caste income ews residence birth death aadhaar aadhar pan voter ration scholarship meeseva mee seva form forms సర్టిఫికెట్ దరఖాస్తు అప్లై కుల ఆదాయ ఆధార్ పాన్ రేషన్", a: () => ({ t: te() ? "📝 సర్టిఫికెట్లు, PAN, ఆధార్ అప్‌డేట్, స్కాలర్‌షిప్ లాంటి ఆన్‌లైన్ అప్లికేషన్లు – డాక్యుమెంట్స్ అప్లోడ్ చేసి పే చేయండి, స్టేటస్ మీ అకౌంట్ లో చూడొచ్చు." : "📝 Certificates, PAN, Aadhaar update, scholarships and other online applications – upload documents, pay, and follow the status in your account.", b: [L("/apply", "📝 Online applications", "📝 ఆన్‌లైన్ అప్లికేషన్లు")] }) },
    { id: "passport", k: "passport visa పాస్‌పోర్ట్ పాస్పోర్ట్", a: () => ({ t: te() ? "🛂 పాస్‌పోర్ట్ అప్లికేషన్ మేము చేస్తాం – డాక్యుమెంట్స్ అప్లోడ్ చేయండి. పాస్‌పోర్ట్ సైజ్ ఫోటోలు కూడా ఇక్కడే." : "🛂 We apply for your passport – upload your documents. Passport-size photos are available here too.", b: [L("/apply", "🛂 Passport application", "🛂 పాస్‌పోర్ట్ అప్లికేషన్"), L("/photo?m=passport", "📷 Passport photos", "📷 పాస్‌పోర్ట్ ఫోటోలు")] }) },
    { id: "resume", k: "resume cv biodata bio data marriage pelli pelli biodata wedding రెజ్యూమ్ బయోడేటా బయో పెళ్ళి వివాహ", a: () => ({ t: te() ? "📄 రెజ్యూమ్ & 💍 పెళ్ళి బయో-డేటా – 30 డిజైన్లు, మీరే ఫోన్ లో తయారు చేసుకోండి. కలర్ PDF డౌన్‌లోడ్." : "📄 Resume & 💍 marriage bio-data – 30 designs each, make it yourself on your phone and download a colour PDF.", b: [L("/resume-maker", "📄 Resume maker", "📄 రెజ్యూమ్"), L("/marriage-bio-data", "💍 Marriage bio-data", "💍 పెళ్ళి బయో-డేటా")] }) },
    { id: "photo", k: "photo photos picture size resize kb compress signature background crop ఫోటో సైజ్ సంతకం", a: () => ({ t: te() ? "📷 ఫోటో సైజ్ / KB మార్చడం, సంతకం రీసైజ్, పాస్‌పోర్ట్ ఫోటోలు – ఫ్రీ టూల్స్:" : "📷 Change photo size / KB, resize signatures, passport photos – free tools:", b: [L("/resize", "📐 Photo & signature resizer", "📐 ఫోటో & సంతకం రీసైజ్"), L("/photo?m=passport", "📷 Passport photos", "📷 పాస్‌పోర్ట్ ఫోటోలు")] }) },
    { id: "pvc", k: "pvc plastic card smart card aadhaar card print pan card dl rc voter card download card", a: () => ({ t: te() ? "🪪 PVC కార్డ్ (ఆధార్ / PAN / ఓటర్ / DL) ప్రింట్ చేస్తాం. కార్డ్ డౌన్‌లోడ్ కావాలంటే downloadmycard.com చూడండి." : "🪪 We print PVC cards (Aadhaar / PAN / Voter / DL). To download your card, use downloadmycard.com.", b: [L("/svc?s=pvc", "🪪 PVC card", "🪪 PVC కార్డ్"), L((shop().downloadMyCardUrl || "https://downloadmycard.com"), "⬇ downloadmycard.com", "⬇ downloadmycard.com")] }) },
    { id: "recharge", k: "recharge mobile recharge dth current bill electricity bill bill payment fastag gas రీఛార్జ్ కరెంట్ బిల్లు", a: () => on("recharge") && ctx && ctx.svc.recharge && ctx.svc.recharge.on ? { t: te() ? "📱 రీఛార్జ్ & బిల్ పేమెంట్:" : "📱 Recharge & bill payments:", b: [L("/svc?s=recharge", "📱 Recharge", "📱 రీఛార్జ్")] }
      : { t: te() ? "📱 ఆన్‌లైన్ రీఛార్జ్ & బిల్ పేమెంట్ త్వరలో వస్తుంది. ఇప్పటికి షాప్ కి రండి లేదా WhatsApp చేయండి." : "📱 Online recharge & bill payment is coming soon. For now please visit the shop or WhatsApp us.", b: [L(wa("Hi NETZONE, I want a recharge"), "💬 WhatsApp", "💬 WhatsApp")] } },
    { id: "mobile", k: "mobile mobiles phone phones smartphone repair service broken screen battery second hand used sell buy accessories charger earphones cover tempered sim మొబైల్ ఫోన్ రిపేర్ సెకండ్ హ్యాండ్ అమ్మాలి కొనాలి ఛార్జర్ సిమ్", a: () => ({ t: te() ? "📱 మొబైల్స్ & రిపేర్లు:" : "📱 Mobiles & repairs:", b: [L("/svc?s=mobileRepair", "🔧 Mobile repair", "🔧 మొబైల్ రిపేర్"), L("/svc?s=usedMobiles", "♻️ Second-hand mobiles", "♻️ సెకండ్ హ్యాండ్ మొబైల్స్"), L("/svc?s=newMobiles", "📱 New mobiles", "📱 కొత్త మొబైల్స్"), L("/svc?s=accessories", "🎧 Accessories", "🎧 యాక్సెసరీస్")] }) },
    { id: "human", k: "call talk speak human person owner contact whatsapp number phone number help support complaint problem issue మాట్లాడాలి కాల్ నంబర్ సహాయం సమస్య కంప్లైంట్", a: () => ({ t: te() ? `మాతో నేరుగా మాట్లాడండి:\n☎ ${call()}` : `Talk to us directly:\n☎ ${call()}`, b: [L(`tel:${call()}`, "📞 Call", "📞 కాల్"), L(wa("Hi NETZONE"), "💬 WhatsApp", "💬 WhatsApp")] }) },
    { id: "hi", k: "hi hii hello hey hai namaste namaskaram good morning evening నమస్తే నమస్కారం హలో", a: () => ({ t: te() ? "నమస్తే 🙏 NETZONE కి స్వాగతం! మీకు ఏం కావాలి?" : "Namaste 🙏 Welcome to NETZONE! How can I help?", chips: 1 }) },
    { id: "thanks", k: "thanks thank thankyou tq ok okay super nice good dhanyavadalu ధన్యవాదాలు థాంక్స్ సూపర్", a: () => ({ t: te() ? "సంతోషం 😊 ఇంకా ఏమైనా కావాలంటే అడగండి." : "Happy to help 😊 Ask me anything else." }) }];
  const CHIPS = [["print", "🖨 Print prices", "🖨 ప్రింట్ ధరలు"], ["time", "🕘 Timings", "🕘 టైమింగ్స్"], ["where", "📍 Address", "📍 అడ్రస్"], ["track", "📦 Track order", "📦 ఆర్డర్ స్టేటస్"], ["jobs", "💼 Jobs", "💼 ఉద్యోగాలు"], ["apply", "📝 Applications", "📝 అప్లికేషన్లు"], ["resume", "📄 Resume", "📄 రెజ్యూమ్"], ["human", "📞 Talk to shop", "📞 షాప్ తో మాట్లాడండి"]];
  const norm = s => " " + String(s || "").toLowerCase().replace(/[^\p{L}\p{M}\p{N}\s]+/gu, " ").replace(/\s+/g, " ") + " ";
  function answer(q) {
    const n = norm(q); let best = null, bs = 0;
    const score = keys => [...new Set(keys.map(k => k.trim().toLowerCase()))].reduce((a, k) => { k = k.trim().toLowerCase(); if (!k) return a; const hit = /^[a-z0-9 ]+$/.test(k) ? n.includes(" " + k + " ") || (k.length > 4 && n.includes(" " + k)) : n.includes(k); return a + (hit ? (k.length > 5 ? 2 : 1) : 0); }, 0);
    for (const f of ((ctx && ctx.bot.faqs) || [])) { const s = score(String(f.keys || "").split(",")) * 1.5; if (s > bs) { bs = s; best = { t: te() && f.te ? f.te : (f.en || f.te), b: f.link ? [{ href: f.link, l: f.linkText || (te() ? "తెరవండి" : "Open") }] : [] }; } }
    for (const i of INT) { const s = score(i.k.split(" ")) + (i.id === "apply" && /\b(apply|application|apply cheyy?ali)\b/.test(n) ? 1 : 0); if (s > bs) { bs = s; best = i.a(); } }
    return bs > 0 ? best : null;
  }

  /* ---------- UI ---------- */
  const css = `#nzbB{position:fixed;right:14px;bottom:${(() => { const b = document.querySelector(".paybar, body > .bar"); return b ? b.offsetHeight + 14 : 18; })()}px;z-index:60;width:56px;height:56px;border-radius:50%;border:0;background:linear-gradient(135deg,#ffd23f,#f5a300);box-shadow:0 6px 18px #0005;font-size:26px;cursor:pointer}
#nzbP{position:fixed;right:12px;bottom:12px;z-index:61;width:min(380px,calc(100vw - 24px));height:min(560px,calc(100vh - 90px));background:#fff;color:#1d1d1d;border-radius:18px;box-shadow:0 12px 40px #0006;display:flex;flex-direction:column;overflow:hidden;font:14px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans Telugu",sans-serif}
#nzbP[hidden],#nzbB[hidden]{display:none}#nzbH{background:#3b1470;color:#fff;padding:12px 14px;display:flex;align-items:center;gap:10px}#nzbH b{flex:1}#nzbH button{background:none;border:0;color:#fff;font-size:22px;cursor:pointer}
#nzbM{flex:1;overflow:auto;padding:12px;background:#f5f3fa}.nzbm{max-width:86%;margin:6px 0;padding:9px 12px;border-radius:14px;white-space:pre-wrap;word-wrap:break-word}.nzbm.b{background:#fff;border:1px solid #e6e1f0;border-top-left-radius:4px}.nzbm.u{background:#5f259f;color:#fff;margin-left:auto;border-top-right-radius:4px}
.nzbl{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 8px}.nzbl a,.nzbl button{background:#fff;border:1.5px solid #5f259f;color:#5f259f;border-radius:16px;padding:5px 11px;font:600 13px system-ui,sans-serif;text-decoration:none;cursor:pointer}.nzbl a.p{background:#5f259f;color:#fff}
#nzbF{display:flex;gap:6px;padding:8px;border-top:1px solid #eee}#nzbF input{flex:1;border:1.5px solid #d8d0e8;border-radius:20px;padding:9px 14px;font:14px system-ui,sans-serif;min-width:0}#nzbF button{border:0;background:#5f259f;color:#fff;border-radius:50%;width:40px;height:40px;font-size:17px;cursor:pointer}`;
  function start() {
    const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
    const btn = document.createElement("button"); btn.id = "nzbB"; btn.setAttribute("aria-label", "Help"); btn.textContent = "💬"; document.body.appendChild(btn);
    const p = document.createElement("div"); p.id = "nzbP"; p.hidden = true; p.innerHTML = `<div id="nzbH"><span style="font-size:22px">🤖</span><b></b><button id="nzbX" aria-label="Close">×</button></div><div id="nzbM"></div><form id="nzbF"><input id="nzbI" autocomplete="off" maxlength="200"><button aria-label="Send">➤</button></form>`; document.body.appendChild(p);
    const M = p.querySelector("#nzbM"), I = p.querySelector("#nzbI"); let opened = false, misses = 0;
    const scroll = () => { M.scrollTop = M.scrollHeight; };
    const say = (txt, who) => { const d = document.createElement("div"); d.className = "nzbm " + who; d.textContent = txt; M.appendChild(d); scroll(); };
    const links = (list, chips) => { const d = document.createElement("div"); d.className = "nzbl";
      (list || []).forEach((x, i) => { const a = document.createElement("a"); a.href = x.href; a.textContent = x.l; if (i === 0) a.className = "p"; if (/^https?:/.test(x.href) && !x.href.includes(location.host)) { a.target = "_blank"; a.rel = "noopener"; } d.appendChild(a); });
      if (chips) CHIPS.forEach(c => { const b = document.createElement("button"); b.type = "button"; b.textContent = te() ? c[2] : c[1]; b.onclick = () => ask(b.textContent, c[0]); d.appendChild(b); });
      if (d.children.length) { M.appendChild(d); scroll(); } };
    async function ask(q, intent) {
      say(q, "u"); await load();
      const r = intent ? INT.find(i => i.id === intent).a() : answer(q);
      if (r) { misses = 0; say(r.t, "b"); links(r.b, r.chips); return; }
      misses++; say(te() ? "క్షమించండి 🙏 ఇది నాకు అర్థం కాలేదు. ఈ ప్రశ్న షాప్ కి పంపాను. కింద ఉన్నవి చూడండి లేదా WhatsApp చేయండి." : "Sorry 🙏 I didn't understand that. I've passed your question to the shop. Try one of these or WhatsApp us.", "b");
      links([{ href: wa("Hi NETZONE, " + q), l: "💬 WhatsApp" }], misses < 3);
      fetch(API + "/shop", { method: "POST", headers: { "Content-Type": "application/json" }, keepalive: true, body: JSON.stringify({ action: "botQ", q: String(q).slice(0, 200), page: location.pathname, lang: te() ? "te" : "en" }) }).catch(() => {});
    }
    const open = async () => { p.hidden = false; btn.hidden = true; p.querySelector("#nzbH b").textContent = te() ? "NETZONE సహాయం" : "NETZONE help"; I.placeholder = te() ? "మీ ప్రశ్న టైప్ చేయండి…" : "Type your question…";
      if (!opened) { opened = true; const c = await load(); say((c.bot.greet && (te() ? c.bot.greet.te : c.bot.greet.en)) || (te() ? "నమస్తే 🙏 నేను NETZONE సహాయ బాట్. ప్రింట్ ధరలు, టైమింగ్స్, ఆర్డర్ స్టేటస్, ఉద్యోగాలు – ఏదైనా అడగండి." : "Namaste 🙏 I'm the NETZONE help bot. Ask about print prices, timings, order status, jobs – anything."), "b"); links([], true); }
      setTimeout(() => I.focus(), 50); };
    btn.onclick = open; p.querySelector("#nzbX").onclick = () => { p.hidden = true; btn.hidden = busy(); };
    p.querySelector("#nzbF").onsubmit = e => { e.preventDefault(); const q = I.value.trim(); if (!q) return; I.value = ""; ask(q); };
    load().then(c => { if (c.bot && c.bot.on === false) { btn.remove(); p.remove(); } });
    // step aside while the page shows its own popup / sheet, so the 💬 button never covers its buttons
    let qd = 0; const busy = () => [...document.querySelectorAll(".ov, .dlg, .modal, .sheet, [role=dialog]")].some(e => !e.closest("#nzbP") && !e.hidden && getComputedStyle(e).display !== "none" && e.offsetParent !== null || (e.classList.contains("ov") && !e.hidden));
    new MutationObserver(() => { if (qd) return; qd = requestAnimationFrame(() => { qd = 0; if (p.hidden) btn.hidden = busy(); }); }).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden", "class", "style"] });
  }
  const go = () => setTimeout(start, 1500);   // after the page is up, so it never slows the first screen
  if (document.readyState === "complete") go(); else addEventListener("load", go);
  window.NZBot = { answer: q => answer(q), load };
})();
