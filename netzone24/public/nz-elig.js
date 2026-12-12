// generated from functions/elig.js – keep in step
(() => {
"use strict";
// Who can apply? Same rules are copied into public/notices.html and public/apply.html (keep them in step).
// profile p = { dob:"YYYY-MM-DD", qual:"10th|Inter|ITI|Diploma|Degree|B.Tech|PG", group:"MPC" / "B.Sc (MPC)" / "ECE"…, status:"passed|final",
//               cat:"OC|BC|SC|ST|EWS" (BC-A…BC-E / OBC → BC), caste:"BC-B", gender:"male|female", pwd:bool, state:"Andhra Pradesh" }
const QUALS = ["10th", "Inter", "ITI", "Diploma", "Degree", "B.Tech", "PG"];
const QR = { "10th": 1, "ITI": 2, "Inter": 2, "Diploma": 2, "Degree": 3, "B.Tech": 3, "PG": 4 };
const CATS = ["OC", "BC", "SC", "ST", "EWS"];
const LOCAL = { AP: "Andhra Pradesh", TS: "Telangana" };
const norm = x => String(x || "").toLowerCase().replace(/[^a-z0-9&]+/g, " ").trim();
// does the person's group / branch fit one of the allowed streams? ("B.Sc" fits "B.Sc (MPC)", "MPC" fits "B.Sc (MPC)" too)
function streamOk(group, streams) {
  const g = norm(group); if (!g) return null;
  return streams.some(st => { const s = norm(st); return s && (g === s || g.includes(s) || s.includes(g) || g.split(" ").includes(s)); });
}

function ageOn(dob, ref) {
  const a = new Date(dob + "T00:00:00"), b = new Date(ref + "T00:00:00"); if (isNaN(a) || isNaN(b)) return null;
  let y = b.getFullYear() - a.getFullYear(); if (b.getMonth() < a.getMonth() || (b.getMonth() === a.getMonth() && b.getDate() < a.getDate())) y--; return y;
}
// → { s: "yes" | "maybe" | "no", why: [codes] }   codes are translated on the page
function check(n, p, today) {
  if (!p || !p.dob) return null;
  const e = n.elig || {}, why = []; let s = "yes";
  const no = (c, v) => { s = "no"; why.push([c, v]); }, maybe = (c, v) => { if (s === "yes") s = "maybe"; why.push([c, v]); };
  if (e.gender === "female" && p.gender === "male") no("women");
  if (e.gender === "male" && p.gender === "female") no("men");
  const age = ageOn(p.dob, e.ageDate || n.lastDate || today);
  const relax = (p.cat === "BC" ? e.relaxObc : p.cat === "SC" ? e.relaxSc : p.cat === "ST" ? e.relaxSt : 0) || 0;
  const maxA = e.maxAge ? e.maxAge + relax + (p.pwd ? (e.relaxPwd || 0) : 0) : 0;
  if (age != null) {
    if (e.minAge && age < e.minAge) no("minAge", e.minAge);
    else if (maxA && age > maxA) no("maxAge", maxA);
    else if (!e.minAge && !e.maxAge) maybe("ageUnknown");
  }
  const streams = Array.isArray(e.streams) ? e.streams.filter(Boolean) : [];
  if (e.minQual && QR[e.minQual]) {
    const pr = QR[p.qual] || 0, need = QR[e.minQual], final = p.status === "final";
    if (pr < need) no("qual", e.minQual);
    else if (pr === need && final && !e.appearingOk) no("passed", e.minQual);
    else if (["ITI", "Diploma", "B.Tech"].includes(e.minQual) && p.qual !== e.minQual && !(e.minQual === "ITI" && p.qual === "Diploma") && !(e.minQual === "Diploma" && p.qual === "B.Tech")) maybe("branch", e.minQual);
    else if (streams.length && pr === need) { const ok = streamOk(p.group, streams); if (ok === false) no("stream", streams.join(", ")); else if (ok === null) maybe("stream", streams.join(", ")); }
    else if (streams.length && pr > need && streamOk(p.group, streams) === false) maybe("stream", streams.join(", "));
  } else maybe("qualUnknown");
  const loc = LOCAL[e.local] || "";
  if (loc && p.state && loc !== p.state && p.state !== e.local) maybe("local", loc);
  return { s, why, age };
}
// exam / govt fee in rupees for this person (null = not known)
function feeFor(n, p) {
  const f = n.fees || {}, ok = v => typeof v === "number" && v >= 0;
  p = p || {};
  let base = p.cat === "BC" ? f.obc : p.cat === "SC" ? f.sc : p.cat === "ST" ? f.st : p.cat === "EWS" ? f.ews : f.gen;
  if (!ok(base)) base = ok(f.gen) ? f.gen : null;
  if (p.gender === "female" && ok(f.female)) base = base == null ? f.female : Math.min(base, f.female);
  if (p.pwd && ok(f.pwd)) base = base == null ? f.pwd : Math.min(base, f.pwd);
  return base;
}
// charges = { app, ai, aiOn, aiSeparate, payOnline } in rupees
function quote(n, p, ch) {
  const on = ch.on === true;   // our charges are added only when the admin switches them on
  const govt = feeFor(n, p), app = !on ? 0 : typeof n.appCharge === "number" && n.appCharge >= 0 ? n.appCharge : (ch.app || 0), ai = on && ch.aiOn ? (ch.ai || 0) : 0;
  const lines = [];
  if (govt != null) lines.push({ k: "govt", amount: govt });
  if (!on) {} else if (ch.aiSeparate && ai) { lines.push({ k: "app", amount: app }); lines.push({ k: "ai", amount: ai }); }
  else lines.push({ k: "app", amount: app + ai });
  const total = lines.reduce((a, l) => a + l.amount, 0);
  return { lines, total, govtKnown: govt != null, payNow: !!ch.payOnline && govt != null && total > 0 };
}
window.NZElig = { QUALS, CATS, check, feeFor, quote, ageOn, streamOk };
})();
