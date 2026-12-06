"""NETZONE site lo auto edit kalapadaniki - okkasari run cheyyandi.

    python apply_auto_edit.py F:\\path\\to\\site\\public

Ee folder lo index.html undali. Script:
  1. auto-edit.js ni aa folder loki copy chestundi
  2. index.html lo 4 chinna maarpulu chestundi (backup: index.html.bak)
Rendosari run chesina emi padavadu (already unte skip).
"""
import shutil
import sys
from pathlib import Path

MARK = "nzAutoEdit"

EDITS = [
    # 1. script load
    ("</head>",
     '<script src="/auto-edit.js" defer></script>\n</head>'),
    # 2. Pages card lo customer ki ON/OFF option (default ON)
    ('<div class="note" data-i18n="pageNote">',
     '<label class="autofix" style="display:flex;gap:8px;align-items:center;margin:8px 0;font-weight:600">'
     '<input type="checkbox" id="autoFix" checked style="width:20px;height:20px"> '
     '✨ Auto fix photos – bright, crop, B&amp;W · ఫోటో ఆటోగా సరిచేయి</label>\n    '
     '<div class="note" data-i18n="pageNote">'),
    # 3. upload ayina photo ki auto edit
    ('items.push(newItem({ kind: "img", base: await loadImage(f), name: f.name }));',
     'items.push(autoFixItem(newItem({ kind: "img", base: await loadImage(f), name: f.name })));'),
    # 4. helper functions (newItem pakkana)
    ("async function addFiles(files) {",
     r'''// ✨ auto edit: photo chusi crop / bright / contrast / B&W (auto-edit.js). Customer Edit tools lo maarchochu.
const AUTO_KEYS = ["crop", "bright", "contrast", "bw"];
function autoFixOn() { const c = document.getElementById("autoFix"); return !c || c.checked; }
function autoFixItem(it) {
  if (it.kind !== "img" || !it.base || !window.nzAutoEdit || !autoFixOn()) return it;
  try { const r = window.nzAutoEdit(it.base); if (r.changed) { Object.assign(it, r.edit); it.autoEdit = { ...r.edit }; it.cache = null; } }
  catch (e) { console.warn("auto edit", e); }
  return it;
}
function autoUntouched(it) { return it.autoEdit && AUTO_KEYS.every(k => JSON.stringify(it[k]) === JSON.stringify(it.autoEdit[k])); }
document.addEventListener("change", e => {
  if (!e.target || e.target.id !== "autoFix") return;
  try { localStorage.setItem("nzAutoFix", e.target.checked ? "1" : "0"); } catch {}
  items.forEach(it => {
    if (e.target.checked) { if (!it.autoEdit) autoFixItem(it); }
    else if (autoUntouched(it)) { Object.assign(it, { crop: null, bright: 0, contrast: 0, bw: false }); it.autoEdit = null; it.cache = null; }
  });
  renderPages(); schedulePreview(0);
});
document.addEventListener("DOMContentLoaded", () => { const c = document.getElementById("autoFix"); try { if (c && localStorage.getItem("nzAutoFix") === "0") c.checked = false; } catch {} });

async function addFiles(files) {'''),
]


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__); return 2
    site = Path(sys.argv[1])
    index = site / "index.html"
    if not index.exists():
        print(f"index.html ledu: {index}"); return 1
    here = Path(__file__).resolve().parent
    shutil.copy2(here / "auto-edit.js", site / "auto-edit.js")
    print(f"✓ auto-edit.js -> {site}")
    s = index.read_text(encoding="utf-8")
    if "autoFixItem(" in s:
        print("✓ index.html lo already undi - emi maarchaledu (auto-edit.js matrame update ayyindi)"); return 0
    for old, new in EDITS:
        n = s.count(old)
        if n != 1:
            print(f"✗ index.html lo ee line {n} saarlu undi (1 undali), emi maarchaledu:\n   {old[:80]}")
            return 1
    shutil.copy2(index, index.with_suffix(".html.bak"))
    for old, new in EDITS:
        s = s.replace(old, new, 1)
    index.write_text(s, encoding="utf-8")
    print("✓ index.html update ayyindi (paatadi: index.html.bak)")
    print("Ippudu: firebase deploy --only hosting")
    return 0


if __name__ == "__main__":
    sys.exit(main())
