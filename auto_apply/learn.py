"""
నేర్చుకునే మోడ్ (Learn mode)
==========================
మీరు Chrome లో అప్లికేషన్ చేత్తో నింపుతుంటే, బాట్ ప్రతి బాక్స్ / క్లిక్ నోట్ చేసుకుంటుంది:
  - ఏ సెక్షన్ (A. B. C. ...), బాక్స్ లేబుల్, బాక్స్ రకం (టెక్స్ట్ / లిస్ట్ / రేడియో / టిక్ / ఫైల్ / తేదీ)
  - లిస్ట్ / రేడియో లో ఏది ఎంచుకున్నారు (ఉదా "Aadhaar Card")
  - టెక్స్ట్ బాక్స్ లో విలువ కాదు, దాని ఆకారం మాత్రమే (ఉదా "10 అంకెలు", "dd-mm-yyyy")
  - ప్రతి బటన్ క్లిక్ (Next ...) దగ్గర స్క్రీన్‌షాట్
అన్నీ customers/learn/<service>_<time>/ లో సేవ్ అవుతాయి. ఆ ఫోల్డర్ zip చేసి పంపండి -> రెసిపీ సరిచేస్తాం.

    learn.bat voter_new          (లేదా)   python learn.py voter_new
    ఆపడానికి: ఈ విండోలో Ctrl+C, లేదా Chrome మూసేయండి

గమనిక: స్క్రీన్‌షాట్లలో కస్టమర్ వివరాలు కనిపిస్తాయి. మీ సొంత వివరాలతో నేర్పించండి, లేదా కస్టమర్ అనుమతితో మాత్రమే పంపండి.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path

import yaml

BASE = Path(__file__).resolve().parent

# పేజీలో ప్రతి మార్పు / క్లిక్ ని window.__ddLearn లో పెడుతుంది (ప్రతి పేజీ, ప్రతి ఫ్రేమ్)
_INIT_JS = r"""
(() => {
  if (window.__ddLearnOn) return; window.__ddLearnOn = true; window.__ddLearn = [];
  const section = e => {
    let p = e.parentElement;
    for (let i = 0; i < 14 && p; i++, p = p.parentElement) {
      const first = ((p.innerText || '').trim().split('\n')[0] || '').trim();
      if (/^[A-Z]\.\s+\S/.test(first)) return first.slice(0, 60);
    }
    return '';
  };
  const own = e => {
    const t = [];
    if (e.id) document.querySelectorAll('label[for="' + CSS.escape(e.id) + '"]').forEach(l => t.push(l.innerText));
    const l = e.closest && e.closest('label'); if (l) t.push(l.innerText);
    t.push(e.getAttribute('aria-label') || '');
    return t.filter(Boolean).join(' | ').replace(/\s+/g, ' ').trim().slice(0, 120);
  };
  const near = e => {
    const out = [];
    let p = e.parentElement;
    for (let i = 0; i < 4 && p; i++, p = p.parentElement) {
      const tx = (p.innerText || '').replace(/\s+/g, ' ').trim();
      if (tx && tx.length < 200) out.push(tx);
    }
    return out;
  };
  const shape = v => {
    v = (v || '').trim();
    if (!v) return 'empty';
    if (/^\d{4}-\d{2}-\d{2}$/.test(v)) return 'date yyyy-mm-dd';
    if (/^\d{2}[-/]\d{2}[-/]\d{4}$/.test(v)) return 'date dd-mm-yyyy';
    if (/^\d{2}[-/]\d{4}$/.test(v)) return 'mm-yyyy';
    if (/^\d+$/.test(v)) return v.length + ' digits';
    if (/^[\x00-\x7F]+$/.test(v)) return 'english text ' + v.length + ' chars';
    return 'other-script text ' + v.length + ' chars';
  };
  const push = (ev, e, extra) => {
    window.__ddLearn.push(Object.assign({
      t: Date.now(), ev, url: location.href.slice(0, 120), section: section(e),
      tag: e.tagName.toLowerCase(), type: e.type || '', name: e.name || '', id: e.id || '',
      placeholder: e.getAttribute('placeholder') || '', label: own(e), near: near(e),
      disabled: !!e.disabled, readonly: !!e.readOnly, required: !!e.required,
    }, extra));
  };
  document.addEventListener('change', ev => {
    const e = ev.target;
    if (!e || !e.tagName) return;
    if (e.tagName === 'SELECT') {
      push('select', e, {chosen: (e.selectedOptions[0] || {}).text || '',
                         options: [...e.options].slice(0, 40).map(o => o.text.trim())});
    } else if (e.type === 'radio' || e.type === 'checkbox') {
      let lt = '';
      if (e.id) { const l = document.querySelector('label[for="' + CSS.escape(e.id) + '"]'); if (l) lt = l.innerText; }
      if (!lt && e.closest('label')) lt = e.closest('label').innerText;
      if (!lt && e.nextElementSibling) lt = e.nextElementSibling.innerText || '';
      push(e.type, e, {chosen: (lt || e.value || '').trim().slice(0, 80), checked: e.checked});
    } else if (e.type === 'file') {
      push('file', e, {files: e.files ? e.files.length : 0, accept: e.accept || ''});
    } else {
      push('text', e, {shape: shape(e.value)});
    }
  }, true);
  document.addEventListener('click', ev => {
    const e = ev.target && ev.target.closest ? ev.target.closest('button, a, [role=button], [role=option], li, span, td, th, div') : null;
    if (!e) return;
    if (/^(INPUT|SELECT|TEXTAREA|LABEL)$/.test(ev.target.tagName)) return;
    const text = (e.innerText || e.value || '').replace(/\s+/g, ' ').trim();
    if (!text || text.length > 60) return;
    push('click', e, {text, isButton: /^(BUTTON|A)$/.test(e.tagName) || e.getAttribute('role') === 'button'});
  }, true);
})();
"""


def portal_url(service: str) -> str:
    r = yaml.safe_load((BASE / "recipes" / f"{service}.yaml").read_text(encoding="utf-8")) or {}
    for step in r.get("steps", []):
        if isinstance(step, dict) and "goto" in step:
            url = step["goto"]
            return url if "://" in url else (BASE / url).resolve().as_uri()
    raise SystemExit(f"{service} రెసిపీ లో goto లేదు")


def main() -> int:
    service = sys.argv[1] if len(sys.argv) > 1 else "voter_new"
    headless = "--headless" in sys.argv
    cfg = yaml.safe_load((BASE / "config.yaml").read_text(encoding="utf-8")) or {}
    b = cfg.get("browser", {})
    out = BASE / cfg.get("folders", {}).get("root", "customers") / "learn" / f"{service}_{dt.datetime.now():%Y%m%d_%H%M%S}"
    (out / "screens").mkdir(parents=True, exist_ok=True)
    events = (out / "events.jsonl").open("a", encoding="utf-8")
    print(f"నేర్చుకునే మోడ్: {service}\nసేవ్ అయ్యేది: {out}\nChrome లో మీరు మామూలుగా అప్లికేషన్ నింపండి. ఆపడానికి Ctrl+C లేదా Chrome మూసేయండి.")

    from playwright.sync_api import sync_playwright
    launch = {"headless": headless}
    if b.get("channel"):
        launch["channel"] = b["channel"]
        if sys.platform.startswith("win"):
            launch["chromium_sandbox"] = True
    # బాట్ (start_watch) నడుస్తున్నా ఇబ్బంది లేకుండా వేరే Chrome ప్రొఫైల్
    prof = (BASE / (b.get("profile_dir", "browser_profile") + "_learn")).resolve()
    n_ev = n_shot = 0
    last_section = ""
    with sync_playwright() as p:
        try:
            ctx = p.chromium.launch_persistent_context(str(prof), no_viewport=True, **launch)
        except Exception as e:  # noqa: BLE001
            print(f"Chrome ఓపెన్ కాలేదు: {e}\nlearn.bat ఇంకోటి తెరిచి ఉంటే మూసి మళ్ళీ ప్రయత్నించండి.")
            return 1
        ctx.add_init_script(_INIT_JS)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(portal_url(service), wait_until="domcontentloaded")
        try:
            while ctx.pages:
                for pg in list(ctx.pages):
                    try:
                        pg.evaluate(_INIT_JS)  # ముందే ఓపెన్ అయిన పేజీల్లో కూడా
                        evs = pg.evaluate("() => { const x = window.__ddLearn || []; window.__ddLearn = []; return x; }")
                    except Exception:  # noqa: BLE001  (పేజీ మారుతోంది)
                        continue
                    for ev in evs:
                        events.write(json.dumps(ev, ensure_ascii=False) + "\n")
                        n_ev += 1
                        what = ev.get("chosen") or ev.get("shape") or ev.get("text") or ""
                        lab = (ev.get("label") or (ev.get("near") or [""])[0] or ev.get("placeholder") or ev.get("name"))[:50]
                        print(f"  [{ev.get('section')[:25] or '-'}] {ev['ev']}: {lab} -> {what}")
                        new_sec = ev.get("section") and ev.get("section") != last_section
                        if (ev["ev"] == "click" and ev.get("isButton")) or new_sec:
                            last_section = ev.get("section") or last_section
                            n_shot += 1
                            name = f"{n_shot:03d}_{(ev.get('section') or 'page')[:2].strip('. ')}_{ev['ev']}.png"
                            try:
                                pg.wait_for_timeout(600)
                                pg.screenshot(path=str(out / "screens" / name), full_page=True)
                            except Exception:  # noqa: BLE001
                                pass
                    events.flush()
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            try:
                (out / "last_page_fields.txt").write_text(_dump(ctx), encoding="utf-8")
            except Exception:  # noqa: BLE001
                pass
            events.close()
            try:
                ctx.close()
            except Exception:  # noqa: BLE001
                pass
    print(f"\nఅయ్యింది: {n_ev} మార్పులు, {n_shot} స్క్రీన్‌షాట్లు -> {out}\nఈ ఫోల్డర్ zip చేసి పంపండి.")
    return 0


def _dump(ctx) -> str:
    import auto_apply
    parts = []
    for pg in ctx.pages:
        try:
            parts.append(pg.url + "\n" + pg.evaluate(auto_apply._DUMP_JS))
        except Exception:  # noqa: BLE001
            pass
    return "\n\n".join(parts)


if __name__ == "__main__":
    sys.exit(main())
