"""
ఆధార్ కార్డ్ ఫోటోల నుంచి వివరాలు ఆటోమేటిక్‌గా చదవడం (టైపింగ్ అవసరం లేదు).

ఆధార్ మీద ఉన్న QR కోడ్ లో UIDAI పెట్టిన పేరు, పుట్టిన తేదీ, లింగం, C/O, పూర్తి అడ్రస్ ఉంటాయి.
OCR లాగా తప్పులు రావు. ఏ ఫార్మాట్ అయినా సరే: పూర్తి A4 e-Aadhaar, సగం కట్ చేసినది, PVC కార్డ్ ముందు/వెనక.
QR స్పష్టంగా కనిపించాలి (ఫోన్ ఫోటో అయితే ఫోకస్ లో, వెలుతురులో).

ఫోల్డర్ లో:
    photo*.jpg        -> కస్టమర్ పాస్‌పోర్ట్ ఫోటో (ఉంటే)
    మిగతా ఫోటోలు      -> ఆధార్ (ముందు/వెనక) - అన్నీ కలిపి ఒకే aadhaar.jpg గా తయారవుతుంది (అప్‌లోడ్ కోసం)

Command line test:  python aadhaar_reader.py <folder>
"""
from __future__ import annotations

import gzip
import io
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageOps

IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
GENERATED = {"aadhaar.jpg", "aadhaar_qr_photo.jpg"}
MAX_UPLOAD_BYTES = 1_900_000  # ECI పోర్టల్ 2MB లోపు

SECURE_FIELDS = ["email_mobile_indicator", "reference_id", "name", "dob", "gender", "care_of",
                 "district", "landmark", "house", "location", "pincode", "post_office",
                 "state", "street", "sub_district", "vtc"]


class AadhaarReadError(Exception):
    pass


# --------------------------------------------------------------------------- #
# QR decoding
# --------------------------------------------------------------------------- #
def _qr_texts(img: Image.Image) -> list[str]:
    import zxingcpp

    img = ImageOps.exif_transpose(img).convert("RGB")
    tries = [img, ImageOps.grayscale(img), ImageOps.autocontrast(ImageOps.grayscale(img))]
    w, h = img.size
    if max(w, h) < 1600:  # చిన్న ఫోటో -> పెద్దది చేసి ప్రయత్నం
        s = 1600 / max(w, h)
        tries.append(ImageOps.grayscale(img).resize((int(w * s), int(h * s)), Image.LANCZOS))
    if max(w, h) > 3000:  # చాలా పెద్ద స్కాన్ -> చిన్నది చేసి
        s = 2400 / max(w, h)
        tries.append(ImageOps.grayscale(img).resize((int(w * s), int(h * s)), Image.LANCZOS))
    for t in tries:
        res = zxingcpp.read_barcodes(t, formats=zxingcpp.BarcodeFormat.QRCode, try_rotate=True)
        texts = [r.text for r in res if r.text]
        if texts:
            return texts
    return []


def _parse_secure(text: str) -> dict:
    n = int(text)
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big")
    data = gzip.decompress(raw)
    parts = data.split(b"\xff")
    off = 1 if parts and parts[0].startswith(b"V") and len(parts[0]) <= 3 else 0
    info = {}
    for i, key in enumerate(SECURE_FIELDS):
        if off + i < len(parts):
            info[key] = parts[off + i].decode("utf-8", "replace").strip()
    info["qr_version"] = parts[0].decode() if off else "V1"
    # ఫోటో (JPEG2000) - optional
    for marker in (b"\x00\x00\x00\x0cjP  ", b"\xff\x4f\xff\x51"):
        pos = data.find(marker)
        if pos != -1:
            info["_photo_bytes"] = data[pos:len(data) - 256]
            break
    return info


def _parse_xml(text: str) -> dict:
    el = ET.fromstring(text[text.find("<"):])
    a = el.attrib
    dob = a.get("dob") or (f"01-01-{a['yob']}" if a.get("yob") else "")
    return {"name": a.get("name", ""), "dob": dob, "gender": a.get("gender", ""),
            "care_of": a.get("co", ""), "house": a.get("house", ""), "street": a.get("street", ""),
            "landmark": a.get("lm", ""), "location": a.get("loc", ""), "vtc": a.get("vtc", ""),
            "post_office": a.get("po", ""), "sub_district": a.get("subdist", ""),
            "district": a.get("dist", ""), "state": a.get("state", ""), "pincode": a.get("pc", ""),
            "reference_id": (a.get("uid") or "")[-4:], "qr_version": "XML"}


def parse_qr_text(text: str) -> dict:
    text = text.strip()
    if text.isdigit() and len(text) > 100:
        return _parse_secure(text)
    if "PrintLetterBarcodeData" in text or text.startswith("<?xml"):
        return _parse_xml(text)
    raise AadhaarReadError("ఇది ఆధార్ QR కాదు")


# --------------------------------------------------------------------------- #
# Normalise to customer.json fields
# --------------------------------------------------------------------------- #
def _relation(care_of: str) -> tuple[str, str]:
    m = re.match(r"\s*([SDWC])\s*/\s*O\s*[:\-.]?\s*(.*)", care_of or "", re.I)
    if not m:
        return "father", (care_of or "").strip()
    kind = {"S": "father", "D": "father", "W": "husband", "C": "father"}[m.group(1).upper()]
    return kind, m.group(2).strip().strip(",")


def to_customer(info: dict) -> dict:
    dob = info.get("dob", "")
    m = re.match(r"(\d{2})[-/](\d{2})[-/](\d{4})", dob)
    dob_iso = f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else dob
    g = (info.get("gender") or "").upper()[:1]
    rel_type, rel_name = _relation(info.get("care_of", ""))
    addr_parts = [info.get(k, "") for k in ("house", "street", "landmark", "location", "vtc", "post_office")]
    address = ", ".join(p for p in addr_parts if p)
    return {
        "name": info.get("name", ""),
        "dob": dob_iso,
        "dob_dmy": "-".join(reversed(dob_iso.split("-"))) if m else dob,
        "gender": {"M": "M", "F": "F", "T": "T"}.get(g, g),
        "relation_type": rel_type,
        "relation_name": rel_name,
        "father_name": rel_name if rel_type == "father" else "",
        "care_of": info.get("care_of", ""),
        "house": info.get("house", ""),
        "street": info.get("street", ""),
        "landmark": info.get("landmark", ""),
        "village": info.get("vtc", ""),
        "post_office": info.get("post_office", ""),
        "mandal": info.get("sub_district", ""),
        "district": info.get("district", ""),
        "state": info.get("state", ""),
        "pincode": info.get("pincode", ""),
        "address": address,
        "aadhaar_last4": (info.get("reference_id") or "")[:4],
        "source": f"aadhaar_qr_{info.get('qr_version', '')}",
    }


# --------------------------------------------------------------------------- #
# Folder processing
# --------------------------------------------------------------------------- #
def _images(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir()
                  if p.is_file() and p.suffix.lower() in IMG_EXTS and p.name.lower() not in GENERATED)


def combine_for_upload(paths: list[Path], dest: Path) -> None:
    """ముందు + వెనక ఫోటోలు ఒకదాని కింద ఒకటి పెట్టి 2MB లోపు ఒకే JPG."""
    imgs = [ImageOps.exif_transpose(Image.open(p)).convert("RGB") for p in paths]
    width = min(1400, max(i.width for i in imgs))
    imgs = [i.resize((width, int(i.height * width / i.width)), Image.LANCZOS) for i in imgs]
    sheet = Image.new("RGB", (width, sum(i.height for i in imgs) + 20 * (len(imgs) - 1)), "white")
    y = 0
    for i in imgs:
        sheet.paste(i, (0, y))
        y += i.height + 20
    for q in (88, 80, 70, 60, 50, 40):
        buf = io.BytesIO()
        sheet.save(buf, "JPEG", quality=q, optimize=True)
        if buf.tell() <= MAX_UPLOAD_BYTES:
            break
        if q == 50:
            sheet = sheet.resize((sheet.width * 3 // 4, sheet.height * 3 // 4), Image.LANCZOS)
    dest.write_bytes(buf.getvalue())


def read_folder(folder: Path, service: str | None = None, extra: dict | None = None) -> dict:
    """ఫోల్డర్ లో ఆధార్ ఫోటోలు చదివి customer.json రాస్తుంది. వివరాలు return చేస్తుంది."""
    imgs = _images(folder)
    photos = [p for p in imgs if p.stem.lower().startswith("photo")]
    cards = [p for p in imgs if p not in photos]
    if not cards:
        raise AadhaarReadError("ఆధార్ ఫోటో ఫోల్డర్ లో లేదు")

    info = None
    for p in cards:
        try:
            for text in _qr_texts(Image.open(p)):
                try:
                    info = parse_qr_text(text)
                    break
                except Exception:
                    continue
        except Exception:
            continue
        if info:
            break
    if not info:
        raise AadhaarReadError(
            "ఆధార్ QR కోడ్ చదవలేకపోయాను. QR ఉన్న వైపు స్పష్టమైన ఫోటో (ఫోకస్, వెలుతురు) పెట్టండి, "
            "లేదా ఎంట్రీ ఫారం లో వివరాలు నింపండి")

    data = to_customer(info)
    if service:
        data["service"] = service
    if extra:
        data.update({k: v for k, v in extra.items() if v})

    combine_for_upload(cards, folder / "aadhaar.jpg")
    if photos:
        data.setdefault("files", {})["photo"] = photos[0].name
    elif info.get("_photo_bytes"):
        try:  # QR లో ఉన్న చిన్న ఫోటో - అసలు ఫోటో లేకపోతే బ్యాకప్
            Image.open(io.BytesIO(info["_photo_bytes"])).convert("RGB").save(folder / "aadhaar_qr_photo.jpg")
            data["photo_warning"] = "కస్టమర్ ఫోటో లేదు - ఆధార్ QR లోని చిన్న ఫోటో మాత్రమే ఉంది"
        except Exception:
            pass

    (folder / "customer.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return data


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    try:
        d = read_folder(Path(sys.argv[1]))
        print(json.dumps(d, indent=2, ensure_ascii=False))
    except AadhaarReadError as e:
        print("❌", e)
        sys.exit(2)
