"""
కస్టమర్ ఎంట్రీ ఫారం
==================
బ్రౌజర్ లో చిన్న ఫారం: సర్వీస్ ఎంచుకుని, వివరాలు నింపి, ఫోటోలు అప్‌లోడ్ చేసి Save నొక్కితే
customers/inbox/<service>/<NAME_MOBILE>/ ఫోల్డర్ తయారవుతుంది. auto_apply.py --watch దాన్ని వెంటనే తీసుకుంటుంది.

    python entry_form.py          # PC లో మాత్రమే:  http://localhost:8800
    python entry_form.py --lan    # షాప్ Wi-Fi లో ఫోన్ నుంచి కూడా (ఫోన్ కెమెరాతో డాక్యుమెంట్ ఫోటోలు)
"""
from __future__ import annotations

import argparse
import html
import json
import re
import socket
import webbrowser
from email.parser import BytesParser
from email.policy import default as email_policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import yaml

BASE = Path(__file__).resolve().parent
ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".pdf", ".webp"}
MAX_UPLOAD = 40 * 1024 * 1024


def load_services() -> dict:
    data = yaml.safe_load((BASE / "services.yaml").read_text(encoding="utf-8"))
    services = data["services"]
    for svc in services.values():  # *common alias లిస్ట్ లోపల లిస్ట్ అవుతుంది -> flatten
        flat = []
        for f in svc.get("fields", []):
            flat.extend(f if isinstance(f, list) else [f])
        svc["fields"] = flat
        svc.setdefault("files", [])
    return services


def inbox_dir() -> Path:
    cfg = yaml.safe_load((BASE / "config.yaml").read_text(encoding="utf-8")) or {}
    folders = cfg.get("folders", {})
    return (BASE / folders.get("root", "customers") / folders.get("inbox", "inbox")).resolve()


CSS = """
body{font-family:'Noto Sans Telugu',sans-serif;max-width:640px;margin:0 auto;padding:12px;background:#f5f6f8}
h1{font-size:22px}h2{font-size:18px;margin-top:22px}
label{display:block;margin:10px 0 3px;font-weight:600}
input,select,textarea{width:100%;padding:9px;font-size:16px;box-sizing:border-box;border:1px solid #bbb;border-radius:6px}
.req:after{content:' *';color:#c00}
button,.btn{display:inline-block;margin-top:18px;padding:12px 22px;font-size:17px;background:#1565c0;color:#fff;border:0;border-radius:8px;text-decoration:none}
.svc{display:block;margin:8px 0;padding:14px;background:#fff;border-radius:8px;text-decoration:none;color:#111;border:1px solid #ddd;font-size:17px}
.ok{background:#e8f5e9;padding:14px;border-radius:8px}.err{background:#ffebee;padding:14px;border-radius:8px}
"""


def page(title: str, body: str) -> bytes:
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{html.escape(title)}</title><style>{CSS}</style></head>"
            f"<body>{body}</body></html>").encode("utf-8")


def home(services: dict) -> bytes:
    links = "".join(f"<a class='svc' href='/form/{k}'>{html.escape(v['title'])}</a>"
                    for k, v in services.items())
    return page("DigiDocs ఎంట్రీ", f"<h1>DigiDocs – కొత్త కస్టమర్</h1><p>సర్వీస్ ఎంచుకోండి:</p>{links}")


def form(key: str, svc: dict) -> bytes:
    rows = []
    for f in svc["fields"]:
        k, lab, t = f["key"], html.escape(f["label"]), f.get("type", "text")
        req = " required" if f.get("required") else ""
        cls = " class='req'" if f.get("required") else ""
        pat = f" pattern='{html.escape(f['pattern'])}'" if f.get("pattern") else ""
        if t == "select":
            opts = "<option value=''>--</option>" + "".join(
                f"<option value='{html.escape(str(v))}'>{html.escape(str(l))}</option>"
                for v, l in f["options"].items())
            inp = f"<select name='{k}'{req}>{opts}</select>"
        elif t == "textarea":
            inp = f"<textarea name='{k}' rows='3'{req}></textarea>"
        else:
            inp = f"<input type='{'date' if t == 'date' else 'text'}' name='{k}'{req}{pat}>"
        rows.append(f"<label{cls}>{lab}</label>{inp}")
    files = []
    for f in svc["files"]:
        req = " required" if f.get("required") else ""
        cls = " class='req'" if f.get("required") else ""
        files.append(f"<label{cls}>{html.escape(f['label'])}</label>"
                     f"<input type='file' name='file_{f['key']}' accept='image/*,.pdf'{req}>")
    body = (f"<a href='/'>← వెనక్కి</a><h1>{html.escape(svc['title'])}</h1>"
            f"<form method='post' action='/save/{key}' enctype='multipart/form-data'>"
            f"<h2>వివరాలు</h2>{''.join(rows)}<h2>డాక్యుమెంట్లు (ఫోటో / PDF)</h2>{''.join(files)}"
            f"<button type='submit'>Save – అప్లికేషన్ మొదలుపెట్టు</button></form>")
    return page(svc["title"], body)


def parse_multipart(headers, raw: bytes) -> tuple[dict, dict]:
    msg = BytesParser(policy=email_policy).parsebytes(
        b"Content-Type: " + headers["Content-Type"].encode() + b"\r\n\r\n" + raw)
    fields, files = {}, {}
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if filename:
            if payload:
                files[name] = (filename, payload)
        else:
            fields[name] = payload.decode("utf-8", "replace").strip()
    return fields, files


def save(key: str, svc: dict, fields: dict, files: dict) -> Path:
    errors = []
    data = {"service": key}
    for f in svc["fields"]:
        v = fields.get(f["key"], "")
        if f.get("required") and not v:
            errors.append(f"{f['label']} ఇవ్వలేదు")
        if v and f.get("pattern") and not re.fullmatch(f["pattern"], v):
            errors.append(f"{f['label']} సరిగా లేదు")
        if v:
            data[f["key"]] = v
    for f in svc["files"]:
        if f.get("required") and f"file_{f['key']}" not in files:
            errors.append(f"{f['label']} అప్‌లోడ్ చేయలేదు")
    for fname, _ in files.values():
        if Path(fname).suffix.lower() not in ALLOWED_EXT:
            errors.append(f"{fname}: jpg/png/pdf మాత్రమే")
    if errors:
        raise ValueError("<br>".join(html.escape(e) for e in errors))

    safe = re.sub(r"[^A-Za-z0-9]+", "_", data.get("name", "CUSTOMER")).strip("_").upper()[:30] or "CUSTOMER"
    folder_name = f"{safe}_{data.get('mobile', '')}".rstrip("_")
    base = inbox_dir() / key
    base.mkdir(parents=True, exist_ok=True)
    # inbox లోకి నేరుగా రాస్తే auto_apply సగం కాపీ ఫోల్డర్ తీసుకోవచ్చు -> ముందు _tmp లో రాసి, తర్వాత rename
    tmp = base / f"_tmp_{folder_name}"
    tmp.mkdir(parents=True, exist_ok=True)
    for f in svc["files"]:
        item = files.get(f"file_{f['key']}")
        if item:
            fname, payload = item
            (tmp / f"{f['key']}{Path(fname).suffix.lower()}").write_bytes(payload)
    (tmp / "customer.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    dest = base / folder_name
    n = 2
    while dest.exists():
        dest = base / f"{folder_name}_{n}"
        n += 1
    tmp.rename(dest)
    return dest


class Handler(BaseHTTPRequestHandler):
    services: dict = {}

    def _send(self, body: bytes, code: int = 200):
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.services = load_services()  # services.yaml మార్చితే restart అవసరం లేదు
        if self.path == "/":
            return self._send(home(self.services))
        m = re.fullmatch(r"/form/(\w+)", self.path)
        if m and m.group(1) in self.services:
            return self._send(form(m.group(1), self.services[m.group(1)]))
        self._send(page("404", "<p>పేజీ లేదు. <a href='/'>హోమ్</a></p>"), 404)

    def do_POST(self):
        self.services = load_services()
        m = re.fullmatch(r"/save/(\w+)", self.path)
        if not m or m.group(1) not in self.services:
            return self._send(page("404", "<p>సర్వీస్ లేదు</p>"), 404)
        length = int(self.headers.get("Content-Length", 0))
        if length > MAX_UPLOAD:
            return self._send(page("పెద్ద ఫైల్", "<p class='err'>ఫైల్స్ చాలా పెద్దవి (40MB లోపు)</p>"), 413)
        key = m.group(1)
        try:
            fields, files = parse_multipart(self.headers, self.rfile.read(length))
            dest = save(key, self.services[key], fields, files)
            body = (f"<div class='ok'><h2>✅ సేవ్ అయ్యింది</h2><p>{html.escape(dest.name)}</p>"
                    f"<p>ఆటో-అప్లై ఇప్పుడు ఈ అప్లికేషన్ మొదలుపెడుతుంది. OTP కోసం బీప్ వస్తుంది.</p></div>"
                    f"<a class='btn' href='/form/{key}'>ఇంకో కస్టమర్ (అదే సర్వీస్)</a> "
                    f"<a class='btn' href='/'>హోమ్</a>")
            self._send(page("సేవ్", body))
        except ValueError as e:
            self._send(page("తప్పు", f"<div class='err'><h2>సరిచేయండి</h2><p>{e}</p></div>"
                                     f"<a class='btn' href='javascript:history.back()'>వెనక్కి</a>"), 400)

    def log_message(self, fmt, *args):
        pass


def lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8800)
    ap.add_argument("--lan", action="store_true", help="షాప్ Wi-Fi లో ఫోన్ నుంచి కూడా ఓపెన్ అవ్వాలి")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    host = "0.0.0.0" if args.lan else "127.0.0.1"
    srv = ThreadingHTTPServer((host, args.port), Handler)
    url = f"http://localhost:{args.port}"
    print(f"ఎంట్రీ ఫారం: {url}")
    if args.lan:
        print(f"ఫోన్ నుంచి (అదే Wi-Fi): http://{lan_ip()}:{args.port}")
    print(f"ఫోల్డర్లు ఇక్కడ: {inbox_dir()}")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
