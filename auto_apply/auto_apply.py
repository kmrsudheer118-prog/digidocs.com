"""
DigiDocs Auto Apply
===================
Customer folder (photo + documents + customer.json) chusi, website lo
application form ni browser lo automatic ga fill chestundi. Meeru screen
chustu untaru; OTP / CAPTCHA / final check daggara script aagi meeru
cheyyamani adugutundi. Success ayyaka result ni DigiDocs website ki pampistundi.

Usage:
    python auto_apply.py               # inbox lo unna anni customers ni okasari process
    python auto_apply.py --watch       # inbox folder ni chustu, kotta folder vaste auto start
    python auto_apply.py --sync        # website ki pampalekapoyina results ni malli pampu
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import socket
import sys
import threading
import time
import traceback
from pathlib import Path

import yaml

BASE = Path(__file__).resolve().parent
FILE_EXTS = (".jpg", ".jpeg", ".png", ".pdf", ".webp")
READ_ERROR = "READ_ERROR.txt"


# --------------------------------------------------------------------------- #
# Config / folders
# --------------------------------------------------------------------------- #
def load_config(path: Path) -> dict:
    cfg = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    folders = cfg.setdefault("folders", {})
    root = (path.parent / folders.get("root", "customers")).resolve()
    for name in ("inbox", "processing", "done", "failed"):
        p = root / folders.get(name, name)
        p.mkdir(parents=True, exist_ok=True)
        folders[name] = p
    cfg.setdefault("browser", {})
    cfg.setdefault("website", {})
    cfg["_recipes_dir"] = (path.parent / cfg.get("recipes_dir", "recipes")).resolve()
    cfg["_pending_sync"] = root / "pending_sync.jsonl"
    return cfg


_STATUS_PAGE = None  # బాట్ Chrome మొదటి ట్యాబ్: తెలుగు లాగ్ ఇక్కడ సరిగ్గా కనిపిస్తుంది (cmd లో డబ్బాలు వస్తాయి)


def log(msg: str) -> None:
    line = f"[{dt.datetime.now():%H:%M:%S}] {msg}"
    try:
        print(line, flush=True)
    except UnicodeEncodeError:
        print(line.encode("ascii", "replace").decode(), flush=True)
    if _STATUS_PAGE is not None:
        try:
            _STATUS_PAGE.evaluate("""l => { const ul = document.getElementById('log'); if (!ul) return;
                const li = document.createElement('li'); li.textContent = l; ul.prepend(li);
                while (ul.children.length > 300) ul.lastChild.remove(); }""", line)
        except Exception:
            pass


# --------------------------------------------------------------------------- #
# Customer folder
# --------------------------------------------------------------------------- #
class Customer:
    """One folder = one customer application.

    Folder lo undalsinavi:
        customer.json   -> {"service": "<recipe name>", "name": "...", ...}
        photo.jpg       -> files ni peru (stem) tho recipe lo vadatam: {file: photo}
        aadhaar.pdf ...
    """

    def __init__(self, folder: Path, service_hint: str | None = None):
        self.folder = folder
        self.id = folder.name
        info = folder / "customer.json"
        if not info.exists():
            raise ValueError(f"{folder.name}: customer.json ledu")
        self.data: dict = json.loads(info.read_text(encoding="utf-8"))
        self.data.setdefault("customer_id", self.id)
        self.service = self.data.get("service") or service_hint
        if not self.service:
            raise ValueError(f"{folder.name}: customer.json lo 'service' ledu")

    def file(self, key: str) -> Path:
        # customer.json lo "files": {"photo": "my pic.jpg"} ani explicit ga ichhina
        explicit = (self.data.get("files") or {}).get(key)
        if explicit:
            p = self.folder / explicit
            if p.exists():
                return p
        for p in sorted(self.folder.iterdir()):
            if p.is_file() and p.stem.lower() == key.lower() and p.suffix.lower() in FILE_EXTS:
                return p
        raise FileNotFoundError(f"{self.id}: '{key}' file folder lo dorakaledu")

    def fmt(self, value, strict: bool = True):
        """'{name}' laanti placeholders ni customer data tho replace chestundi.
        strict=False: ledu ante '?' (messages kosam)."""
        if not isinstance(value, str):
            return value

        def repl(m):
            key = m.group(1)
            cur = self.data
            for part in key.split("."):
                if isinstance(cur, dict) and part in cur:
                    cur = cur[part]
                elif not strict:
                    return "?"
                else:
                    raise KeyError(f"{self.id}: customer.json lo '{key}' ledu")
            return str(cur)

        return re.sub(r"\{([\w.]+)\}", repl, value)


# --------------------------------------------------------------------------- #
# Recipe runner (one YAML file per website / service)
# --------------------------------------------------------------------------- #
def load_recipe(cfg: dict, service: str) -> dict:
    path = cfg["_recipes_dir"] / f"{service}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Recipe ledu: {path.name} (recipes/ folder lo create cheyyandi)")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def human_step(page, cust: Customer, spec, interactive: bool) -> None:
    """OTP / CAPTCHA / payment laantivi meeru cheyyali. Script wait chestundi."""
    if isinstance(spec, str):
        spec = {"message": spec}
    msg = cust.fmt(spec.get("message", "Browser lo mee step complete cheyyandi"), strict=False)
    until = spec.get("until")
    until_filled = spec.get("until_filled")
    until_url = spec.get("until_url")  # e.g. login ayyaka URL lo "dashboard" vaste continue
    timeout = int(spec.get("timeout", 600)) * 1000
    print("\a", end="")  # beep
    log(f"👉 [{cust.id}] MEERU CHEYYANDI: {msg}")
    if until_url:
        log(f"   (login / page complete ayyaka automatic ga continue avutundi)")
        page.wait_for_url(re.compile(until_url), timeout=timeout)
        page.wait_for_load_state("domcontentloaded")
    elif until_filled:
        log(f"   ('{until_filled}' box lo type cheyyagane automatic ga continue avutundi)")
        page.wait_for_function(
            "([s, n]) => { const e = document.querySelector(s); return e && e.value.trim().length >= n; }",
            arg=[until_filled, int(spec.get("min_length", 1))], timeout=timeout)
        page.wait_for_timeout(int(spec.get("after_seconds", 2)) * 1000)
    elif until:
        log(f"   (page lo '{until}' kanipinchagane automatic ga continue avutundi)")
        page.wait_for_selector(until, timeout=timeout, state="visible")
    elif interactive:
        input("   Ayyaka ikkada Enter press cheyyandi... ")
    else:
        raise RuntimeError("Human step ki 'until' selector ivvali (non-interactive mode)")


# --------------------------------------------------------------------------- #
# Assist mode: page lo ye form unna, box pakkana unna label chadivi fill chestundi
# --------------------------------------------------------------------------- #
_FIND_JS = r"""
([labelRe, notRe, kinds, secRe, optRe, allowRO]) => {
  const ore = optRe ? new RegExp(optRe, 'i') : null;
  const re = new RegExp(labelRe, 'i');
  const nre = notRe ? new RegExp(notRe, 'i') : null;
  const sre = secRe ? new RegExp(secRe, 'i') : null;
  // ఏ సెక్షన్ లో ఉంది ("B. Personal Details", "C. Name and Surname of any one of the relatives" ...)
  const section = e => {
    let p = e.parentElement;
    for (let i = 0; i < 14 && p; i++, p = p.parentElement) {
      const first = ((p.innerText || '').trim().split('\n')[0] || '').trim();
      if (/^[A-Z]\.\s+\S/.test(first)) return first;   // "B. Personal Details" (లేబుల్ "1. First Name" కాదు)
    }
    return '';
  };
  const vis = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
  const own = e => {
    const t = [];
    if (e.id) document.querySelectorAll('label[for="' + CSS.escape(e.id) + '"]').forEach(l => t.push(l.innerText));
    const l = e.closest('label'); if (l) t.push(l.innerText);
    const lb = e.getAttribute('aria-labelledby');
    if (lb) lb.split(/\s+/).forEach(i => { const x = document.getElementById(i); if (x) t.push(x.innerText); });
    t.push(e.getAttribute('aria-label') || '', e.getAttribute('placeholder') || '', e.getAttribute('name') || '', e.id || '');
    return t.join(' | ');
  };
  // పక్కన ఉన్న text: లెవెల్ వారీగా (దగ్గర label ముందు). ఉదా "+91" బాక్స్ -> పైన "Mobile Number ..." 
  const up = n => e => {
    let p = e.parentElement;
    for (let i = 0; i < n && p; i++) p = p.parentElement;
    const tx = p ? (p.innerText || '').trim() : '';
    return tx.length < 320 ? tx : '';
  };
  const els = [...document.querySelectorAll(kinds)].filter(e =>
      !e.dataset.ddDone && !e.disabled && (allowRO || !e.readOnly) && (e.type === 'file' || vis(e)) &&
      (!sre || sre.test(section(e))) &&
      (!ore || (e.tagName === 'SELECT' && e.selectedIndex <= 0 && [...e.options].some(o => ore.test(o.text)))));
  if (ore) {   // లేబుల్ ఏదైనా: ఈ సెక్షన్ లో ఆ ఆప్షన్ ఉన్న ఖాళీ select
    for (const e of els) { const id = 'dd' + Math.random().toString(36).slice(2); e.dataset.ddId = id; return id; }
    return null;
  }
  for (const pass of [own, up(0), up(1), up(2), up(3)]) {   // ముందు బాక్స్ సొంత label, తర్వాత పక్కన ఉన్న text
    for (const e of els) {
      const t = pass(e);
      if (t && re.test(t) && !(nre && nre.test(t))) {
        const id = 'dd' + Math.random().toString(36).slice(2);
        e.dataset.ddId = id;
        return id;
      }
    }
  }
  return null;
}
"""

_SECTION_FN = r"""
  const section = e => {
    let p = e.parentElement;
    for (let i = 0; i < 14 && p; i++, p = p.parentElement) {
      const first = ((p.innerText || '').trim().split('\n')[0] || '').trim();
      if (/^[A-Z]\.\s+\S/.test(first)) return first;
    }
    return '';
  };
  const vis = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
"""

_RADIO_JS = r"""
([groupRe, valueRe, secRe, type]) => {
  const g = new RegExp(groupRe, 'i'), v = new RegExp(valueRe, 'i');
  const sre = secRe ? new RegExp(secRe, 'i') : null;
""" + _SECTION_FN + r"""
  const labelOf = r => {
    let lt = '';
    if (r.id) { const l = document.querySelector('label[for="' + CSS.escape(r.id) + '"]'); if (l) lt = l.innerText; }
    if (!lt && r.closest('label')) lt = r.closest('label').innerText;
    if (!lt && r.nextElementSibling) lt = r.nextElementSibling.innerText || '';
    if (!lt && r.parentElement && r.parentElement.nextElementSibling) lt = r.parentElement.nextElementSibling.innerText || '';
    return (lt || r.value || '').trim();
  };
  for (const r of document.querySelectorAll('input[type=' + type + ']')) {
    if (r.dataset.ddDone || r.disabled || !vis(r)) continue;   // disabled (సెక్షన్ ఇంకా ఓపెన్ కాలేదు) -> తర్వాత
    const lt = labelOf(r);
    let box = r.parentElement, gt = '';
    for (let i = 0; i < 5 && box; i++, box = box.parentElement) gt = box.innerText || '';
    if (!(v.test(lt) && g.test(gt) && (!sre || sre.test(section(r))))) continue;
    if (!r.checked) {
      const l = r.id && document.querySelector('label[for="' + CSS.escape(r.id) + '"]');
      (l || r).click();
      if (!r.checked) r.click();
    }
    if (!r.checked) return null;                     // పడలేదు -> మళ్ళీ ప్రయత్నం
    if (type === 'radio' && r.name)
      document.querySelectorAll('input[type=radio][name="' + CSS.escape(r.name) + '"]').forEach(x => x.dataset.ddDone = '1');
    r.dataset.ddDone = '1';
    return lt;
  }
  return null;
}
"""

# mm-yyyy లాంటి నెల పికర్ (టైప్ చేయనివ్వదు): సంవత్సరం వరకు < నొక్కి, నెల పేరు నొక్కుతుంది. ఒక్కో కాల్ కి ఒక్క అడుగు.
_PICKER_JS = r"""
([year, month]) => {
  const vis = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
  const months = ['january','february','march','april','may','june','july','august','september','october','november','december'];
  let pop = null;
  for (const e of document.querySelectorAll('div,table,bs-datepicker-container,ul')) {
    if (!vis(e)) continue;
    const t = (e.innerText || '').toLowerCase();
    if (t.length < 260 && /jan/.test(t) && /dec/.test(t) && /\b\d{4}\b/.test(t) && (!pop || pop.contains(e))) pop = e;
  }
  if (!pop) return 'nopopup';
  const leaves = [...pop.querySelectorAll('*')].filter(e => vis(e) && !e.children.length || /^(button|th|td|span|a)$/i.test(e.tagName) && vis(e));
  const yEl = leaves.find(e => /^\s*\d{4}\s*$/.test(e.innerText || ''));
  if (!yEl) return 'noyear';
  const cur = parseInt(yEl.innerText, 10);
  if (cur !== year) {
    const want = cur > year ? /^\s*[‹«<]\s*$|prev/i : /^\s*[›»>]\s*$|next/i;
    const btn = leaves.find(e => want.test((e.innerText || '').trim()) || want.test(e.className && e.className.baseVal === undefined ? e.className : '')
                                 || want.test(e.getAttribute('aria-label') || ''));
    if (!btn) return 'nobutton';
    btn.click();
    return 'step';
  }
  const m = months[month - 1];
  const mEl = leaves.find(e => { const t = (e.innerText || '').trim().toLowerCase(); return t === m || t === m.slice(0, 3); });
  if (!mEl) return 'nomonth';
  mEl.click();
  return 'done';
}
"""

# సెక్షన్ పూర్తయితే (ఖాళీ తప్పనిసరి బాక్స్ లేకపోతే) దాని "Next" బటన్. Submit / Preview ఎప్పుడూ కాదు.
_NEXT_JS = r"""
(clicked) => {
""" + _SECTION_FN + r"""
  for (const b of document.querySelectorAll('button, a.btn, input[type=button]')) {
    const t = (b.innerText || b.value || '').replace(/[↓⬇\s]+/g, ' ').trim();
    if (!/^next$/i.test(t) || b.disabled || b.getAttribute('aria-disabled') === 'true' || !vis(b)) continue;
    const sec = section(b);
    if (!sec || clicked.includes(sec)) continue;
    let box = b.parentElement;
    while (box && !((box.innerText || '').trim().startsWith(sec))) box = box.parentElement;
    if (!box) continue;
    const empty = [...box.querySelectorAll('input, select, textarea')].some(e => {
      if (e.disabled || /^(hidden|button|submit|checkbox|radio)$/.test(e.type)) return false;
      if (e.type !== 'file' && !vis(e)) return false;
      const isEmpty = e.type === 'file' ? !(e.files && e.files.length) : !(e.value || '').trim();
      const req = e.required || e.getAttribute('aria-required') === 'true' || e.classList.contains('ng-invalid')
                  || e.getAttribute('aria-invalid') === 'true';
      return isEmpty && req;
    });
    if (empty) continue;
    b.scrollIntoView({block: 'center'});
    b.click();
    return sec;
  }
  return null;
}
"""

# డీబగ్: పేజీలో కనిపించే బాక్సులు (విలువలు కాదు, లేబుల్స్ మాత్రమే) -> _fields_debug.txt
_DUMP_JS = r"""
() => {
""" + _SECTION_FN + r"""
  const out = [];
  for (const e of document.querySelectorAll('input:not([type=hidden]), select, textarea')) {
    if (e.type !== 'file' && !vis(e)) continue;
    let p = e.parentElement, near = '';
    for (let i = 0; i < 3 && p; i++, p = p.parentElement) { const t = (p.innerText || '').trim(); if (t.length < 200) near = t; }
    out.push([section(e).slice(0, 30), e.tagName.toLowerCase() + ':' + (e.type || ''),
              (e.disabled ? 'DIS ' : '') + (e.readOnly ? 'RO ' : '') + (/^(checkbox|radio)$/.test(e.type) ? (e.checked ? 'checked' : 'unchecked') : (e.value || '').trim() ? 'filled' : 'empty'),
              'name=' + (e.name || e.id || ''), 'ph=' + (e.placeholder || ''), near.replace(/\s+/g, ' ').slice(0, 90)].join(' | '));
  }
  return out.join('\n');
}
"""


def _iso_date(value: str) -> str:
    m = re.fullmatch(r"(\d{2})[-/.](\d{2})[-/.](\d{4})", value.strip())
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else value


def _month_picker(page, loc, value: str) -> bool:
    """value = 'MM-YYYY'. పికర్ ఓపెన్ చేసి సంవత్సరం + నెల నొక్కుతుంది."""
    m = re.fullmatch(r"(\d{1,2})[-/](\d{4})", value.strip())
    if not m:
        return False
    month, year = int(m.group(1)), int(m.group(2))
    loc.click()
    page.wait_for_timeout(400)
    for _ in range(80):
        r = page.evaluate(_PICKER_JS, [year, month])
        if r == "done":
            page.wait_for_timeout(300)
            return bool(loc.input_value().strip())
        if r != "step":
            return False
        page.wait_for_timeout(120)
    return False


def _fill_one(page, cust: Customer, f: dict) -> str | None:
    value = cust.fmt(f.get("value", ""), strict=False) if "value" in f else None
    if value in ("", "?") and "file" not in f:
        return None
    if f.get("kind") == "select_has_option":   # ఉదా: సెక్షన్ లో "Aadhaar" ఆప్షన్ ఉన్న select ఏదైనా
        el_id = page.evaluate(_FIND_JS, [".", None, "select", f.get("section"), re.escape(value), False])
        if not el_id:
            return None
        loc = page.locator(f'[data-dd-id="{el_id}"]')
        idx = loc.evaluate("(e, v) => [...e.options].findIndex(o => o.text.toLowerCase().includes(v.toLowerCase()))", value)
        loc.select_option(index=idx)
        loc.evaluate("e => e.dataset.ddDone = '1'")
        return f"{f.get('name', 'select')} = {value}"
    labels = f["labels"] if isinstance(f["labels"], str) else "|".join(f["labels"])
    nots = f.get("not")
    nots = nots if (nots is None or isinstance(nots, str)) else "|".join(nots)
    if f.get("kind") in ("radio", "checkbox"):
        hit = page.evaluate(_RADIO_JS, [labels, f"^\\s*{re.escape(value)}", f.get("section"), f["kind"]])
        return f"{f.get('name', labels)} = {hit}" if hit else None
    text_kinds = "input:not([type=hidden]):not([type=file]):not([type=radio]):not([type=checkbox]):not([type=submit]):not([type=button]), textarea"
    kinds = "input[type=file]" if "file" in f else text_kinds + ", select"
    if f.get("only") == "select":
        kinds = "select"
    elif f.get("only") == "input" or f.get("kind") == "month_picker":
        kinds = text_kinds
    el_id = page.evaluate(_FIND_JS, [labels, nots, kinds, f.get("section"), None, f.get("kind") == "month_picker"])
    if not el_id:
        return None
    loc = page.locator(f'[data-dd-id="{el_id}"]')
    done = lambda: loc.evaluate("e => e.dataset.ddDone = '1'")  # noqa: E731
    try:
        if "file" in f:
            path = cust.file(f["file"])
            loc.set_input_files(str(path))
            done()
            return f"{f.get('name', labels)} <- {path.name}"
        tag = loc.evaluate("e => e.tagName")
        if tag == "SELECT":
            alts = [value] + [cust.fmt(v, strict=False) for v in f.get("alt_values", [])]
            idx = loc.evaluate("""(e, vs) => { for (let v of vs) { v = (v || '').toLowerCase(); if (!v || v === '?') continue;
                let o = [...e.options].findIndex(o => o.value !== '' && o.text.trim().toLowerCase() === v);
                if (o < 0) o = [...e.options].findIndex(o => o.value !== '' && (o.text.toLowerCase().includes(v) ||
                          v.includes(o.text.trim().toLowerCase()) && o.text.trim().length > 2));
                if (o >= 0) return o; } return -1; }""", alts)
            if idx is None or idx < 0:
                # లిస్ట్ ఇంకా లోడ్ అవుతోంది కావచ్చు (రాష్ట్రం ఎంచుకున్నాక జిల్లాలు వస్తాయి) -> ~15 సెకన్లు మళ్ళీ ప్రయత్నం
                tries = loc.evaluate("e => (e.dataset.ddTries = (+e.dataset.ddTries || 0) + 1)")
                if tries < 10:
                    loc.evaluate("e => delete e.dataset.ddId")
                    return None
                done()
                return f"{f.get('name', labels)}: '{value}' లిస్ట్ లో లేదు - మీరు ఎంచుకోండి"
            loc.select_option(index=idx)
        else:
            if loc.input_value().strip():  # పోర్టల్ ఇప్పటికే నింపింది / మీరు టైప్ చేశారు
                done()
                return None
            itype = (loc.get_attribute("type") or "").lower()
            if f.get("kind") == "month_picker" or loc.evaluate("e => e.readOnly"):
                ok = _month_picker(page, loc, value)
                if not ok:   # పికర్ దొరకలేదు -> readonly తీసి టైప్
                    loc.evaluate("e => e.removeAttribute('readonly')")
                    loc.click()
                    page.keyboard.type(value, delay=40)
                    page.keyboard.press("Tab")
                done()
                return f"{f.get('name', labels)} = {loc.input_value() or value}"
            if itype == "date":           # బ్రౌజర్ తేదీ బాక్స్ YYYY-MM-DD మాత్రమే తీసుకుంటుంది
                loc.fill(_iso_date(value))
            else:
                loc.fill(value)
                if loc.input_value() != value:  # కొన్ని date/React boxes -> key by key
                    loc.click()
                    page.keyboard.type(value, delay=30)
        done()
        return f"{f.get('name', labels)} = {value}"
    except Exception as e:  # noqa: BLE001
        done()
        return f"{f.get('name', labels)}: నింపలేకపోయాను ({str(e).splitlines()[0][:60]})"


def assist(page, cust: Customer, spec: dict) -> None:
    """మీరు పేజీలు మారుస్తూ ఉంటే (లాగిన్...), ప్రతి పేజీలో సరిపడే బాక్సులు బాట్ నింపుతుంది.
    auto_next: సెక్షన్ లో తప్పనిసరి బాక్సులన్నీ నిండితే బాట్ Next నొక్కుతుంది (Submit / Preview ఎప్పుడూ కాదు).
    success_text కనిపించేవరకు (లేదా timeout) నడుస్తుంది."""
    timeout = int(spec.get("timeout", 1800))
    success = re.compile(spec["success_text"], re.I) if spec.get("success_text") else None
    auto_next = spec.get("auto_next", False)
    print("\a", end="")
    log(f"👉 [{cust.id}] MEERU CHEYYANDI: {cust.fmt(spec.get('message', ''), strict=False)}")
    end = time.time() + timeout
    filled: set[int] = set()
    next_done: list[str] = []
    last_fill = time.time()
    last_dump = 0.0
    while time.time() < end:
        try:
            if success and success.search(page.inner_text("body", timeout=3000)):
                log(f"   [{cust.id}] ✓ success page kanipinchindi")
                return
            for i, f in enumerate(spec.get("fields", []) + spec.get("uploads", [])):
                if f.get("once", True) and i in filled:
                    continue  # ఒక వివరం ఒక్క బాక్స్ లోనే (ఇంకో సెక్షన్ లో అదే పేరు ఉన్న బాక్స్ లో పడకుండా)
                try:
                    msg = _fill_one(page, cust, f)
                except Exception as e:  # noqa: BLE001  ఒక బాక్స్ ఎర్రర్ మిగతావాటిని ఆపకూడదు
                    if "closed" in str(e).lower():
                        raise
                    msg = None
                if msg:
                    filled.add(i)
                    last_fill = time.time()
                    log(f"   [{cust.id}] ✍ {msg}")
            if auto_next and time.time() - last_fill > 2.5:
                sec = page.evaluate(_NEXT_JS, next_done)
                if sec:
                    next_done.append(sec)
                    last_fill = time.time()
                    log(f"   [{cust.id}] ➡ Next ({sec})")
            if time.time() - last_dump > 10:
                last_dump = time.time()
                (cust.folder / "_fields_debug.txt").write_text(page.url + "\n" + page.evaluate(_DUMP_JS), encoding="utf-8")
        except Exception as e:  # noqa: BLE001  (page maaruthunnappudu vachhe errors)
            if "closed" in str(e).lower():
                raise
        page.wait_for_timeout(1500)
    raise TimeoutError("Assist timeout - success page raledu")


_PREOPENED: dict[int, str] = {}


def _portal_url(cfg: dict, svc: str | None) -> str | None:
    """రెసిపీ మొదటి goto (పోర్టల్ అడ్రస్)."""
    try:
        r = yaml.safe_load((cfg["_recipes_dir"] / f"{svc}.yaml").read_text(encoding="utf-8")) or {}
        if r.get("draft"):
            return None
        first = (r.get("steps") or [{}])[0]
        url = first.get("goto") if isinstance(first, dict) else None
        if url and "{" not in url:
            return url if re.match(r"^[a-z]+://", url) else (BASE / url).resolve().as_uri()
    except Exception:  # noqa: BLE001
        pass
    return None


def run_steps(page, cust: Customer, steps: list, captured: dict, interactive: bool, slow_ms: int):
    for i, step in enumerate(steps, 1):
        (action, arg), = step.items()
        desc = f"step {i}: {action}"
        if action == "goto":
            url = cust.fmt(arg)
            if not re.match(r"^[a-z]+://", url):  # local file (testing kosam)
                url = (BASE / url).resolve().as_uri()
            if _PREOPENED.pop(id(page), None) == url:   # ఫోల్డర్ రాగానే ముందే ఓపెన్ చేశాం
                page.wait_for_load_state("domcontentloaded")
            else:
                page.goto(url, wait_until="domcontentloaded")
        elif action == "fill":
            page.fill(arg["selector"], cust.fmt(arg["value"]))
        elif action == "type":  # key-by-key (kondaru sites fill ni accept cheyyavu)
            page.click(arg["selector"])
            page.keyboard.type(cust.fmt(arg["value"]), delay=40)
        elif action == "select":
            sel = arg["selector"]
            val = cust.fmt(arg.get("value") or "")
            label = cust.fmt(arg.get("label") or "")
            page.select_option(sel, label=label) if label else page.select_option(sel, value=val)
        elif action == "check":
            page.check(arg if isinstance(arg, str) else arg["selector"])
        elif action == "radio":
            page.check(cust.fmt(arg))
        elif action == "upload":
            f = cust.file(arg["file"])
            page.set_input_files(arg["selector"], str(f))
            desc += f" ({f.name})"
        elif action == "click":
            page.click(cust.fmt(arg if isinstance(arg, str) else arg["selector"]))
        elif action == "press":
            page.keyboard.press(arg)
        elif action == "wait_for":
            spec = {"selector": arg} if isinstance(arg, str) else arg
            page.wait_for_selector(spec["selector"], timeout=int(spec.get("timeout", 30)) * 1000)
        elif action == "wait":
            page.wait_for_timeout(int(float(arg) * 1000))
        elif action == "human":
            human_step(page, cust, arg, interactive)
        elif action == "capture":
            text = page.inner_text(arg["selector"]).strip()
            if arg.get("regex"):
                m = re.search(arg["regex"], text)
                text = m.group(1) if m and m.groups() else (m.group(0) if m else text)
            captured[arg["as"]] = text
            desc += f" -> {arg['as']} = {text}"
        elif action == "assist":
            assist(page, cust, arg)
        elif action == "capture_text":  # పేజీ మొత్తం text లో regex
            m = re.search(arg["regex"], page.inner_text("body"), re.I)
            if m:
                captured[arg["as"]] = m.group(1) if m.groups() else m.group(0)
                desc += f" -> {arg['as']} = {captured[arg['as']]}"
        elif action == "if_visible":  # optional popups (e.g. "Close" button)
            loc = page.locator(arg["selector"])
            if loc.count() and loc.first.is_visible():
                run_steps(page, cust, arg["then"], captured, interactive, slow_ms)
        else:
            raise ValueError(f"Teliyani step: {action}")
        log(f"   [{cust.id}] ✓ {desc}")
        if slow_ms:
            page.wait_for_timeout(slow_ms)


def check_success(page, recipe: dict) -> bool:
    succ = recipe.get("success") or {}
    if "selector" in succ:
        try:
            page.wait_for_selector(succ["selector"], timeout=int(succ.get("timeout", 30)) * 1000)
            return True
        except Exception:
            return False
    if "text" in succ:
        try:
            page.get_by_text(succ["text"]).first.wait_for(timeout=int(succ.get("timeout", 30)) * 1000)
            return True
        except Exception:
            return False
    if "url_contains" in succ:
        return succ["url_contains"] in page.url
    return True  # success rule ivvakapothe, anni steps ayyinte success


def _forget_aadhaar_no(work: Path) -> None:
    """పూర్తి ఆధార్ నంబర్ అప్లికేషన్ అయ్యాక customer.json లో ఉంచం (చివరి 4 అంకెలు మాత్రమే)."""
    cj = work / "customer.json"
    try:
        d = json.loads(cj.read_text(encoding="utf-8"))
        if d.pop("aadhaar_no", None):
            cj.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def process_customer(browser, cfg: dict, folder: Path, interactive: bool,
                     service_hint: str | None = None, page=None) -> dict:
    started = dt.datetime.now()
    result = {"customer_id": folder.name, "started_at": started.isoformat(timespec="seconds")}
    sub = service_hint or ""
    (cfg["folders"]["processing"] / sub).mkdir(parents=True, exist_ok=True)
    work = cfg["folders"]["processing"] / sub / folder.name
    if work.exists():
        shutil.rmtree(work)
    shutil.move(str(folder), str(work))
    context = None
    try:
        cust = Customer(work, service_hint)
        result["service"] = cust.service
        recipe = load_recipe(cfg, cust.service)
        log(f"▶ [{cust.id}] start: {recipe.get('title', cust.service)}")
        if page is not None:  # ఫోల్డర్ రాగానే ఓపెన్ చేసిన ట్యాబ్
            pass
        elif hasattr(browser, "new_context"):  # normal browser -> prati customer ki fresh context
            context = browser.new_context(accept_downloads=True)
            page = context.new_page()
        else:  # persistent profile (login gurtu untundi) -> kotta tab matrame
            page = browser.new_page()
        page.set_default_timeout(int(cfg["browser"].get("step_timeout", 30)) * 1000)
        captured: dict = {}
        run_steps(page, cust, recipe["steps"], captured, interactive,
                  int(cfg["browser"].get("slow_ms", 300)))
        ok = check_success(page, recipe)
        page.screenshot(path=str(work / "result.png"), full_page=True)
        result.update(status="success" if ok else "failed", captured=captured,
                      data={k: v for k, v in cust.data.items() if k not in ("files", "aadhaar_no")})
        if not ok:
            result["error"] = "Success message page lo kanipinchaledu"
    except Exception as e:  # noqa: BLE001
        result.update(status="failed", error=str(e))
        log(f"✗ [{folder.name}] error: {e}")
        if os.environ.get("AUTO_APPLY_DEBUG"):
            traceback.print_exc()
        if page is not None:
            try:
                page.screenshot(path=str(work / "error.png"), full_page=True)
            except Exception:
                pass
    finally:
        if context is not None:
            context.close()
        elif page is not None and not page.is_closed():
            page.close()

    result["finished_at"] = dt.datetime.now().isoformat(timespec="seconds")
    _forget_aadhaar_no(work)
    (work / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    dest_root = cfg["folders"]["done" if result["status"] == "success" else "failed"] / sub
    dest_root.mkdir(parents=True, exist_ok=True)
    dest = dest_root / folder.name
    if dest.exists():
        dest = dest_root / f"{folder.name}_{started:%Y%m%d_%H%M%S}"
    shutil.move(str(work), str(dest))
    icon = "✅" if result["status"] == "success" else "❌"
    log(f"{icon} [{folder.name}] {result['status']} -> {dest}")
    return result


# --------------------------------------------------------------------------- #
# Website sync (DigiDocs website ki result pampadam)
# --------------------------------------------------------------------------- #
def push_to_website(cfg: dict, result: dict) -> bool:
    web = cfg["website"]
    if not web.get("enabled"):
        return False
    url = web.get("webhook_url")
    if not url:
        log("   website.webhook_url config lo ledu")
        return False
    import requests

    headers = {"Content-Type": "application/json"}
    key = os.environ.get(web.get("api_key_env", "DIGIDOCS_API_KEY"))
    if key:
        headers["Authorization"] = f"Bearer {key}"
    try:
        r = requests.post(url, json=result, headers=headers, timeout=20)
        r.raise_for_status()
        log(f"   🌐 website ki pampanu ({r.status_code})")
        return True
    except Exception as e:  # noqa: BLE001
        log(f"   🌐 website ki pampaledu, taruvata retry: {e}")
        return False


def sync_result(cfg: dict, result: dict) -> None:
    web = cfg["website"]
    if not web.get("enabled"):
        return
    if result["status"] != "success" and not web.get("send_failed"):
        return
    if not push_to_website(cfg, result):
        with cfg["_pending_sync"].open("a", encoding="utf-8") as f:
            f.write(json.dumps(result, ensure_ascii=False) + "\n")


def retry_pending(cfg: dict) -> None:
    path: Path = cfg["_pending_sync"]
    if not path.exists() or not cfg["website"].get("enabled"):
        return
    lines = [l for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    left = [l for l in lines if not push_to_website(cfg, json.loads(l))]
    path.write_text("".join(l + "\n" for l in left), encoding="utf-8")
    log(f"Pending sync: {len(lines) - len(left)} pampanu, {len(left)} migilayi")


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def _has_images(p: Path) -> bool:
    return any(f.is_file() and f.suffix.lower() in FILE_EXTS for f in p.iterdir())


def newest_mtime(d: Path) -> float:
    return max([f.stat().st_mtime for f in d.rglob("*") if f.name != READ_ERROR]
               + [d.stat().st_mtime])


def mobile_from_name(name: str) -> str:
    """ఫోల్డర్ పేరు 'akhila_9876543210' -> '9876543210' (లేకపోతే '')."""
    m = re.search(r"(?<!\d)(?:\+?91[-_ ]?)?([6-9]\d{9})(?!\d)", name)
    return m.group(1) if m else ""


def prepare_folder(folder: Path, service: str | None, cfg: dict | None = None) -> None:
    """customer.json lekapothe aadhaar photos nundi automatic ga tayaru chestundi.
    ఫోల్డర్ పేరులో మొబైల్ నంబర్ ఉంటే (NAME_9876543210) అది కూడా."""
    mobile = mobile_from_name(folder.name)
    info = folder / "customer.json"
    if info.exists():
        if mobile:
            d = json.loads(info.read_text(encoding="utf-8"))
            if not d.get("mobile"):
                d["mobile"] = mobile
                info.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
        return
    import aadhaar_reader
    from aadhaar_reader import read_folder

    aadhaar_reader.NAME_ORDER = (cfg or {}).get("name_order", "surname_first")

    allspecs = (cfg or {}).get("image_specs") or {}
    specs = {**(allspecs.get("default") or {}), **(allspecs.get(service or "") or {})}
    data = read_folder(folder, service, extra={"mobile": mobile}, specs=specs)
    log(f"🪪 [{folder.name}] Aadhaar QR nundi chadivanu: {data.get('name')}, {data.get('dob_dmy')}, "
        f"{data.get('district')}" + (f", mobile {mobile}" if mobile else " (folder perulo mobile ledu)"))
    for note in data.get("image_notes", []):
        log(f"   ✂ {note}")
    if data.get("photo_warning"):
        log(f"   ⚠ {data['photo_warning']}")
    (folder / READ_ERROR).unlink(missing_ok=True)


def _dirs(p: Path) -> list[Path]:
    return sorted(d for d in p.iterdir() if d.is_dir() and not d.name.startswith((".", "_")))


def ready_folders(inbox: Path, settle_seconds: int) -> list[tuple[Path, str | None]]:
    """inbox/<service>/<customer>/ (leda inbox/<customer>/ with service in customer.json).
    Copy avvutunna folders ni skip cheyyadaniki: konni seconds maarakapothene ready."""
    now = time.time()
    candidates: list[tuple[Path, str | None]] = []
    for d in _dirs(inbox):
        if (d / "customer.json").exists():
            candidates.append((d, None))
        else:  # service folder (pan/, voter_new/, ...): customer.json leda aadhaar photos unna folders
            candidates.extend((c, d.name) for c in _dirs(d)
                              if (c / "customer.json").exists() or _has_images(c))
    out = []
    for d, service in candidates:
        if now - newest_mtime(d) >= settle_seconds:
            out.append((d, service))
    return out


_LOCK = None


def main() -> int:
    ap = argparse.ArgumentParser(description="DigiDocs auto application filler")
    ap.add_argument("--config", default=str(BASE / "config.yaml"))
    ap.add_argument("--watch", action="store_true", help="inbox ni chustu undu")
    ap.add_argument("--sync", action="store_true", help="pending website sync matrame")
    ap.add_argument("--headless", action="store_true", help="browser chupinchakunda (testing)")
    ap.add_argument("--yes", action="store_true", help="Enter adagakunda (non-interactive)")
    args = ap.parse_args()

    cfg = load_config(Path(args.config))
    if args.sync:
        retry_pending(cfg)
        return 0

    from playwright.sync_api import sync_playwright

    b = cfg["browser"]
    launch = {"headless": args.headless or bool(b.get("headless", False))}
    if b.get("channel") and sys.platform.startswith("win"):
        launch["chromium_sandbox"] = True  # "--no-sandbox" హెచ్చరిక రాకుండా
    if b.get("executable_path"):
        launch["executable_path"] = b["executable_path"]
    if b.get("channel"):  # e.g. "chrome" or "msedge" -> PC lo unna browser
        launch["channel"] = b["channel"]

    inbox = cfg["folders"]["inbox"]
    for svc in cfg.get("service_folders", []):
        (inbox / svc).mkdir(exist_ok=True)
    settle = int(b.get("settle_seconds", 2))
    poll = int(b.get("poll_seconds", 2))
    if args.watch:
        global _LOCK
        try:  # బాట్ ఒక్కటే నడవాలి (స్టార్టప్ లో + మీరు డబుల్-క్లిక్ చేసినా)
            _LOCK = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            _LOCK.bind(("127.0.0.1", 8799))
        except OSError:
            log("బాట్ ఇప్పటికే నడుస్తోంది (Chrome లో 'DigiDocs బాట్' ట్యాబ్ చూడండి). ఈ విండో మూసేయండి.")
            return 0
        import aadhaar_reader
        threading.Thread(target=aadhaar_reader.warm_ocr, daemon=True).start()
    log(f"Inbox: {inbox}")
    summary = {"success": 0, "failed": 0}
    warned: dict[Path, float] = {}  # folder -> newest mtime when we last warned

    with sync_playwright() as p:
        if b.get("profile_dir"):  # login lu gurtu pettukune Chrome profile
            prof = (Path(args.config).parent / b["profile_dir"]).resolve()
            browser = p.chromium.launch_persistent_context(str(prof), accept_downloads=True,
                                                           no_viewport=True, **launch)
            global _STATUS_PAGE
            try:  # మొదటి ట్యాబ్ = స్టేటస్ + తెలుగు లాగ్
                sp = browser.pages[0] if browser.pages else browser.new_page()
                sp.set_content(
                    "<meta charset='utf-8'><title>DigiDocs బాట్</title>"
                    "<body style='font-family:Nirmala UI,Noto Sans Telugu,sans-serif;padding:24px'>"
                    "<h1>🤖 DigiDocs బాట్ రెడీ</h1><p>customers\\inbox లో కస్టమర్ ఫోల్డర్ వేయండి. "
                    "కొత్త ట్యాబ్ లో పోర్టల్ ఓపెన్ అవుతుంది. ఈ ట్యాబ్ క్లోజ్ చేయకండి.</p>"
                    "<h3>లాగ్ (కొత్తది పైన)</h3><ul id='log' style='font-size:15px;line-height:1.6'></ul></body>")
                _STATUS_PAGE = sp
            except Exception:
                pass
        else:
            browser = p.chromium.launch(**launch)
        try:
            while True:
                retry_pending(cfg)
                folders = ready_folders(inbox, 0 if not args.watch else settle)
                for folder, service in folders:
                    if warned.get(folder) == newest_mtime(folder):
                        continue  # mundu warning ichhamu, folder lo emi maarale
                    log(f"📂 [{folder.name}] కొత్త కస్టమర్ - పోర్టల్ ఓపెన్ చేస్తున్నాను, ఆధార్ చదువుతున్నాను...")
                    page = None
                    url = _portal_url(cfg, service) if service else None
                    if url and not hasattr(browser, "new_context"):
                        try:  # ఆధార్ చదివేలోపే Chrome లో పోర్టల్ కనిపించాలి
                            page = browser.new_page()
                            page.bring_to_front()
                            page.goto(url, wait_until="commit")
                            _PREOPENED[id(page)] = url
                        except Exception:  # noqa: BLE001
                            pass
                    try:
                        prepare_folder(folder, service, cfg)
                    except Exception as e:  # noqa: BLE001
                        log(f"⚠ [{folder.name}] {e}")
                        (folder / READ_ERROR).write_text(str(e), encoding="utf-8")
                        warned[folder] = newest_mtime(folder)
                        if page is not None:
                            _PREOPENED.pop(id(page), None)
                            page.close()
                            if _STATUS_PAGE is not None:
                                _STATUS_PAGE.bring_to_front()
                        continue
                    svc = service or json.loads((folder / "customer.json").read_text(encoding="utf-8")).get("service")
                    rpath = cfg["_recipes_dir"] / f"{svc}.yaml"
                    draft = rpath.exists() and (yaml.safe_load(rpath.read_text(encoding="utf-8")) or {}).get("draft")
                    if svc and (not rpath.exists() or draft):
                        why = "draft lo undi (PC lo selectors poorthi cheyyali)" if draft else "inka ledu"
                        log(f"⏸ [{folder.name}] '{svc}' recipe {why} - inbox lo wait chestundi")
                        warned[folder] = newest_mtime(folder)
                        if page is not None:
                            page.close()
                        continue
                    res = process_customer(browser, cfg, folder, interactive=not args.yes,
                                           service_hint=service, page=page)
                    summary[res["status"]] += 1
                    sync_result(cfg, res)
                if not args.watch:
                    break
                if not folders or all(warned.get(f) == newest_mtime(f) for f, _ in folders if f.exists()):
                    time.sleep(poll)
        except KeyboardInterrupt:
            log("Aapesam (Ctrl+C)")
        finally:
            browser.close()
    log(f"Ayyindi: {summary['success']} success, {summary['failed']} failed")
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
