// NETZONE job profile – lists the customer picks from (state, caste category, qualification, group / branch). Saved only on the phone.
(() => {
"use strict";
const STATES = ["Andhra Pradesh", "Telangana", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala",
  "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
  "Andaman & Nicobar Islands", "Chandigarh", "Dadra & Nagar Haveli and Daman & Diu", "Delhi", "Jammu & Kashmir", "Ladakh", "Lakshadweep", "Puducherry"];
// caste category as the state's application forms show it → cat used for fee / age relaxation
const CASTES_AP_TS = [["OC", "OC (Open)"], ["BC-A", "BC-A"], ["BC-B", "BC-B"], ["BC-C", "BC-C"], ["BC-D", "BC-D"], ["BC-E", "BC-E"], ["SC", "SC"], ["ST", "ST"], ["EWS", "EWS"]];
const CASTES_OTHER = [["General", "General / UR"], ["OBC", "OBC (Non-creamy layer)"], ["SC", "SC"], ["ST", "ST"], ["EWS", "EWS"]];
const castesFor = st => (st === "Andhra Pradesh" || st === "Telangana") ? CASTES_AP_TS : CASTES_OTHER;
const catOf = c => /^BC|^OBC/.test(c) ? "BC" : c === "SC" || c === "ST" || c === "EWS" ? c : "OC";
const QUAL = [
  ["10th", "10th / SSC", ["SSC (State board)", "CBSE", "ICSE", "Open school (NIOS / APOSS)"]],
  ["Inter", "Inter / 12th", ["MPC", "BiPC", "MEC", "CEC", "HEC", "Vocational", "Other"]],
  ["ITI", "ITI", ["Electrician", "Fitter", "Welder", "Mechanic Motor Vehicle", "Mechanic Diesel", "Electronics Mechanic", "COPA (Computer)", "Draughtsman Civil", "Draughtsman Mechanical", "Turner", "Machinist", "Wireman", "Plumber", "Refrigeration & AC", "Carpenter", "Other trade"]],
  ["Diploma", "Diploma / Polytechnic", ["Civil", "Mechanical", "EEE", "ECE", "Computer (CME)", "Automobile", "Chemical", "Mining", "Metallurgy", "D.Pharm", "Other"]],
  ["Degree", "Degree / Graduation", ["B.Sc (MPC)", "B.Sc (MPCs)", "B.Sc (MSCs / Computers)", "B.Sc (BZC)", "B.Sc (Nursing)", "B.Sc (Agriculture)", "B.Sc (other)", "B.Com", "B.Com (Computers)", "B.A",
    "BBA", "BCA", "B.Pharm", "B.Ed", "LLB", "MBBS / BDS", "BHM (Hotel management)", "Other degree"]],
  ["B.Tech", "B.Tech / B.E.", ["CSE", "IT", "AI & ML / Data Science", "ECE", "EEE", "Mechanical", "Civil", "Chemical", "Other branch"]],
  ["PG", "Post Graduation (PG)", ["M.Sc", "M.Com", "M.A", "MBA", "MCA", "M.Tech", "M.Pharm", "M.Ed", "Other PG"]]];
const T = {
  en: { title: "👤 Create your job profile", sub: "Fill once – we show only the jobs you can apply for. Saved only on this phone.", name: "Your name", father: "Father's name", dob: "Date of birth",
    gender: "Gender", male: "Male", female: "Female", other: "Transgender", state: "State (where you belong)", caste: "Caste category", qual: "Highest qualification", group: "Group / branch",
    status: "Status", passed: "Passed", final: "Studying final year / appearing", pwd: "Disability (PwD)", no: "No", yes: "Yes", pick: "– select –", save: "✅ Save & show my jobs", skip: "Skip – show all jobs", need: "Please fill" },
  te: { title: "👤 మీ జాబ్ ప్రొఫైల్ తయారు చేయండి", sub: "ఒక్కసారి నింపండి – మీరు అప్లై చేయగలిగే ఉద్యోగాలు మాత్రమే చూపిస్తాం. ఈ ఫోన్‌లో మాత్రమే సేవ్ అవుతుంది.", name: "మీ పేరు", father: "తండ్రి పేరు", dob: "పుట్టిన తేదీ",
    gender: "లింగం", male: "పురుషుడు", female: "స్త్రీ", other: "ట్రాన్స్‌జెండర్", state: "రాష్ట్రం (మీది)", caste: "కుల కేటగిరీ", qual: "అత్యధిక విద్యార్హత", group: "గ్రూప్ / బ్రాంచ్",
    status: "స్థితి", passed: "పాస్ అయ్యాను", final: "ఫైనల్ ఇయర్ చదువుతున్నాను", pwd: "దివ్యాంగులు (PwD)", no: "కాదు", yes: "అవును", pick: "– ఎంచుకోండి –", save: "✅ సేవ్ చేసి నా ఉద్యోగాలు చూపించు", skip: "వదిలేయండి – అన్నీ చూపించు", need: "దయచేసి నింపండి" },
  hi: { title: "👤 अपनी जॉब प्रोफ़ाइल बनाएँ", sub: "एक बार भरें – सिर्फ़ वही नौकरियाँ दिखेंगी जिनके लिए आप योग्य हैं। सिर्फ़ इस फ़ोन में सेव।", name: "आपका नाम", father: "पिता का नाम", dob: "जन्म तिथि",
    gender: "लिंग", male: "पुरुष", female: "महिला", other: "ट्रांसजेंडर", state: "राज्य", caste: "जाति श्रेणी", qual: "सबसे ऊँची योग्यता", group: "ग्रुप / ब्रांच",
    status: "स्थिति", passed: "पास", final: "अंतिम वर्ष / परीक्षा देने वाले", pwd: "दिव्यांग (PwD)", no: "नहीं", yes: "हाँ", pick: "– चुनें –", save: "✅ सेव करें और मेरी नौकरियाँ दिखाएँ", skip: "छोड़ें – सब दिखाएँ", need: "कृपया भरें" } };
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
function load() { try { return JSON.parse(localStorage.getItem("nzProfile") || "null"); } catch { return null; } }
function save(p) { try { localStorage.setItem("nzProfile", JSON.stringify(p)); } catch {} }
const ok = p => !!(p && p.name && p.dob && p.qual && p.caste && p.state);
// what may leave the phone (for job-alert notifications): no name, no father's name
const forServer = p => ({ dob: p.dob, qual: p.qual, group: p.group, status: p.status, cat: p.cat, caste: p.caste, gender: p.gender, pwd: p.pwd, state: p.state });
const summary = p => ok(p) ? `${p.name} · ${p.caste} · ${p.qual}${p.group ? " (" + p.group + ")" : ""}${p.status === "final" ? " – final yr" : ""}` : "";

// draws the form into box; onSave(profile) / onSkip()
function form(box, lang, { onSave, onSkip, extra = "" } = {}) {
  const t = k => (T[lang] || T.en)[k] || T.en[k], p = load() || { gender: "male", state: "Andhra Pradesh", status: "passed", pwd: false };
  const opt = (arr, v) => `<option value="">${t("pick")}</option>` + arr.map(([k, l]) => `<option value="${esc(k)}"${k === v ? " selected" : ""}>${esc(l)}</option>`).join("");
  const today = new Date().toISOString().slice(0, 10);
  box.innerHTML = `<h3>${t("title")}</h3><p class="psub">${t("sub")}</p>
    <div class="two"><div><label>${t("name")} *</label><input id="pf_name" maxlength="60" autocomplete="name" value="${esc(p.name || "")}"></div>
    <div><label>${t("father")} *</label><input id="pf_father" maxlength="60" value="${esc(p.father || "")}"></div>
    <div><label>${t("dob")} *</label><input id="pf_dob" type="date" max="${today}" min="1960-01-01" value="${esc(p.dob || "")}"></div>
    <div><label>${t("gender")}</label><select id="pf_gender">${[["male", t("male")], ["female", t("female")], ["other", t("other")]].map(([k, l]) => `<option value="${k}"${k === p.gender ? " selected" : ""}>${l}</option>`).join("")}</select></div>
    <div><label>${t("state")} *</label><select id="pf_state">${opt(STATES.map(s => [s, s]), p.state)}</select></div>
    <div><label>${t("caste")} *</label><select id="pf_caste"></select></div>
    <div><label>${t("qual")} *</label><select id="pf_qual">${opt(QUAL.map(q => [q[0], q[1]]), p.qual)}</select></div>
    <div><label>${t("group")}</label><select id="pf_group"></select></div>
    <div><label>${t("status")}</label><select id="pf_status"><option value="passed"${p.status !== "final" ? " selected" : ""}>${t("passed")}</option><option value="final"${p.status === "final" ? " selected" : ""}>${t("final")}</option></select></div>
    <div><label>${t("pwd")}</label><select id="pf_pwd"><option value="0">${t("no")}</option><option value="1"${p.pwd ? " selected" : ""}>${t("yes")}</option></select></div></div>
    ${extra}<p class="perr" id="pf_err"></p>
    <div class="bt"><button id="pf_save">${t("save")}</button>${onSkip ? `<button class="g" id="pf_skip">${t("skip")}</button>` : ""}</div>`;
  const $ = id => box.querySelector("#" + id);
  const castes = () => { const cur = $("pf_caste").value || p.caste; $("pf_caste").innerHTML = opt(castesFor($("pf_state").value), cur); if (!$("pf_caste").value && cur) { const c = catOf(cur); $("pf_caste").value = castesFor($("pf_state").value).find(x => catOf(x[0]) === c && (c !== "OC" || true))?.[0] || ""; } };
  const groups = () => { const q = QUAL.find(x => x[0] === $("pf_qual").value), cur = $("pf_group").value || p.group; $("pf_group").innerHTML = q ? opt(q[2].map(g => [g, g]), cur) : `<option value="">–</option>`; $("pf_group").disabled = !q; };
  $("pf_state").onchange = castes; $("pf_qual").onchange = () => { $("pf_group").value = ""; groups(); };
  castes(); groups();
  $("pf_save").onclick = () => {
    const v = { name: $("pf_name").value.trim(), father: $("pf_father").value.trim(), dob: $("pf_dob").value, gender: $("pf_gender").value, state: $("pf_state").value, caste: $("pf_caste").value,
      qual: $("pf_qual").value, group: $("pf_group").value, status: $("pf_status").value, pwd: $("pf_pwd").value === "1" };
    const miss = [["name", v.name], ["father", v.father], ["dob", v.dob], ["state", v.state], ["caste", v.caste], ["qual", v.qual]].filter(x => !x[1]).map(x => t(x[0]));
    if (miss.length) { $("pf_err").textContent = `${t("need")}: ${miss.join(", ")}`; return; }
    v.cat = catOf(v.caste); save(v); onSave && onSave(v, box);
  };
  if (onSkip) $("pf_skip").onclick = () => onSkip();
}
window.NZProfile = { STATES, QUAL, castesFor, catOf, load, save, ok, form, forServer, summary };
})();
