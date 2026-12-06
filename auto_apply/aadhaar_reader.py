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
GENERATED = {"aadhaar.jpg", "aadhaar_qr_photo.jpg", "photo_upload.jpg", "signature_upload.jpg"}
MAX_UPLOAD_BYTES = 1_900_000  # ECI పోర్టల్ 2MB లోపు

SECURE_FIELDS = ["email_mobile_indicator", "reference_id", "name", "dob", "gender", "care_of",
                 "district", "landmark", "house", "location", "pincode", "post_office",
                 "state", "street", "sub_district", "vtc"]


class AadhaarReadError(Exception):
    pass


# --------------------------------------------------------------------------- #
# ఆధార్ నంబర్ (కార్డ్ మీద ప్రింట్ అయినది) - OCR. కొత్త QR లో చివరి 4 అంకెలే ఉంటాయి.
# --------------------------------------------------------------------------- #
_VD = [[0,1,2,3,4,5,6,7,8,9],[1,2,3,4,0,6,7,8,9,5],[2,3,4,0,1,7,8,9,5,6],[3,4,0,1,2,8,9,5,6,7],
       [4,0,1,2,3,9,5,6,7,8],[5,9,8,7,6,0,4,3,2,1],[6,5,9,8,7,1,0,4,3,2],[7,6,5,9,8,2,1,0,4,3],
       [8,7,6,5,9,3,2,1,0,4],[9,8,7,6,5,4,3,2,1,0]]
_VP = [[0,1,2,3,4,5,6,7,8,9],[1,5,7,6,2,8,3,0,9,4],[5,8,0,3,7,9,6,1,4,2],[8,9,1,6,0,4,3,5,2,7],
       [9,4,5,3,1,2,6,8,7,0],[4,2,8,6,5,7,3,9,0,1],[2,7,9,3,8,0,6,4,1,5],[7,0,4,6,9,1,3,2,5,8]]


def valid_aadhaar(num: str) -> bool:
    """12 అంకెలు, 0/1 తో మొదలవదు, Verhoeff checksum సరిగ్గా ఉండాలి (OCR తప్పు అంకె పట్టుకుంటుంది)."""
    if not re.fullmatch(r"[2-9]\d{11}", num):
        return False
    c = 0
    for i, d in enumerate(reversed(num)):
        c = _VD[c][_VP[i % 8][int(d)]]
    return c == 0


_OCR = None


def warm_ocr() -> bool:
    """OCR మోడల్ ముందే లోడ్ (బాట్ స్టార్ట్ అయినప్పుడు) -> కస్టమర్ వచ్చినప్పుడు ఆలస్యం ఉండదు."""
    global _OCR
    if _OCR is None:
        try:
            import logging
            from rapidocr import RapidOCR
            logging.getLogger("RapidOCR").setLevel(logging.ERROR)
            _OCR = RapidOCR()
        except Exception:
            _OCR = False
    return bool(_OCR)


def ocr_aadhaar_number(images: list, last4: str = "") -> str:
    """కార్డ్ ఫోటోల్లో XXXX XXXX XXXX వెతుకుతుంది. QR లోని చివరి 4 అంకెలతో సరిపోలితేనే నమ్ముతుంది."""
    try:
        import numpy as np
        if not warm_ocr():
            return ""
    except Exception:  # rapidocr ఇన్‌స్టాల్ కాలేదు -> మీరు టైప్ చేయాలి
        return ""
    found = []
    for im in images:
        try:
            r = _OCR(np.array(im.convert("RGB")))
            texts = list(r.txts or [])
        except Exception:
            continue
        joined = " ".join(texts)
        for t in texts + [joined]:
            for m in re.finditer(r"(?<!\d)(\d{4})\s?(\d{4})\s?(\d{4})(?!\d)", t):
                num = "".join(m.groups())
                if valid_aadhaar(num) and num not in found:
                    found.append(num)
    if last4:
        found = [n for n in found if n.endswith(last4)]
    return found[0] if len(found) == 1 else ""


# --------------------------------------------------------------------------- #
# QR decoding
# --------------------------------------------------------------------------- #
def _qr_texts(img: Image.Image) -> list[str]:
    return [t for t, _ in _qr_read(img)]


def _qr_read(img: Image.Image) -> list[tuple[str, int]]:
    """(text, orientation degrees) list."""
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
        found = [(r.text, int(getattr(r, "rotation", None) if hasattr(r, "rotation") else getattr(r, "orientation", 0) or 0)) for r in res if r.text]
        if found:
            return found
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
            "reference_id": (a.get("uid") or "")[-4:], "uid": a.get("uid") or "", "qr_version": "XML"}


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


def _split(name: str) -> tuple[str, str]:
    """'Ramu Kumar Pydi' -> ('Ramu Kumar', 'Pydi'). ఒకే పదం అయితే surname ఖాళీ.
    (ఆధార్ లో ఇంటిపేరు ముందు ఉంటే పోర్టల్ లో ఒకసారి చూసి మార్చండి)"""
    parts = (name or "").split()
    if len(parts) <= 1:
        return (name or "").strip(), ""
    return " ".join(parts[:-1]), parts[-1]


def _split_sf(name: str) -> tuple[str, str]:
    """ఇంటిపేరు ముందు: 'Olluru Akhila' -> ('Akhila', 'Olluru'). ఒక్క అక్షరం ఇంటిపేరు ('O Akhila') కూడా."""
    parts = (name or "").split()
    if len(parts) <= 1:
        return (name or "").strip(), ""
    return " ".join(parts[1:]), parts[0]


NAME_ORDER = "surname_first"   # AP/TS ఆధార్ లలో సాధారణంగా ఇంటిపేరు ముందు. వెనక అయితే "surname_last"


def _split_names(name: str, rel_name: str) -> dict:
    sp = _split_sf if NAME_ORDER == "surname_first" else _split
    f, l = sp(name)
    rf, rl = sp(rel_name)
    return {"first_name": f, "last_name": l, "relation_first_name": rf, "relation_last_name": rl}


MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def _dob_parts(dob_iso: str) -> dict:
    """'2005-02-21' -> నెల / సంవత్సరం (ఉంటున్నది ఎప్పటి నుంచి = పుట్టిన నెల, సంవత్సరం)."""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", dob_iso or "")
    if not m:
        return {}
    y, mo = m.group(1), int(m.group(2))
    return {"dob_year": y, "dob_month": f"{mo:02d}", "dob_month_num": str(mo),
            "dob_month_name": MONTHS[mo - 1], "dob_mm_yyyy": f"{mo:02d}/{y}", "dob_mm_yyyy_dash": f"{mo:02d}-{y}"}


def to_customer(info: dict) -> dict:
    dob = info.get("dob", "")
    m = re.match(r"(\d{2})[-/](\d{2})[-/](\d{4})", dob)
    dob_iso = f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else dob
    g = (info.get("gender") or "").upper()[:1]
    rel_type, rel_name = _relation(info.get("care_of", ""))
    addr_parts = [info.get(k, "") for k in ("house", "street", "landmark", "location", "vtc", "post_office")]
    address = ", ".join(p for p in addr_parts if p)
    d = {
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
        **_split_names(info.get("name", ""), rel_name),
        "gender_text": {"M": "Male", "F": "Female", "T": "Third Gender"}.get(g, ""),
        **_dob_parts(dob_iso),
        "place": info.get("vtc") or info.get("location") or info.get("sub_district") or info.get("district", ""),
        "relation_text": {"father": "Father", "husband": "Husband", "mother": "Mother"}.get(rel_type, ""),
    }
    # పోర్టల్ "." తీసుకోదు: K.V.B.Puram -> KVBPuram
    for k in ("first_name", "last_name", "relation_first_name", "relation_last_name", "house", "street",
              "landmark", "village", "post_office", "mandal", "district", "place"):
        if d.get(k):
            d[k] = re.sub(r"\s{2,}", " ", d[k].replace(".", " " if k in ("first_name", "last_name",
                          "relation_first_name", "relation_last_name") else "")).strip(" ,")
    # ఆధార్ లో పోస్ట్ ఆఫీస్ / మండలం లేకపోతే ఊరు (మీరు చెక్ చేయండి)
    d["post_office"] = d["post_office"] or d["village"]
    d["mandal"] = d["mandal"] or d["village"] or d["district"]
    d["place"] = d["place"] or d["village"]
    return d


# --------------------------------------------------------------------------- #
# Folder processing
# --------------------------------------------------------------------------- #
def _images(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir()
                  if p.is_file() and p.suffix.lower() in IMG_EXTS and p.name.lower() not in GENERATED
                  and not p.name.startswith("_"))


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


def read_folder(folder: Path, service: str | None = None, extra: dict | None = None,
                specs: dict | None = None) -> dict:
    """ఫోల్డర్ లో ఆధార్ ఫోటోలు చదివి customer.json రాస్తుంది. ఫోటోలు crop చేసి అప్‌లోడ్ కి రెడీ చేస్తుంది.

    specs = {"photo": {"width":.., "height":.., "max_kb":..}, "signature": {...}}  (పోర్టల్ సైజ్)
    """
    import image_tools as it

    specs = specs or {}
    imgs = _images(folder)
    photos = [p for p in imgs if p.stem.lower().startswith("photo")]
    signs = [p for p in imgs if p.stem.lower().startswith(("sign", "signature"))]
    cards = [p for p in imgs if p not in photos and p not in signs]
    if not cards:
        raise AadhaarReadError("ఆధార్ ఫోటో ఫోల్డర్ లో లేదు")

    info = None
    cropped_cards: list[Image.Image] = []
    notes: list[str] = []
    for p in cards:
        try:
            orig = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
        except Exception:
            continue
        try:
            crop, did_crop = it.crop_document(orig)
        except Exception:  # crop పని చేయకపోతే అసలు ఫోటోనే
            crop, did_crop = orig, False
        found = _qr_read(crop) or (_qr_read(orig) if did_crop else [])
        angle = None
        for text, ori in found:
            try:
                parsed = parse_qr_text(text)
            except Exception:
                continue
            angle = ori
            info = info or parsed
            break
        try:
            cropped_cards.append(it.upright(crop, -angle if angle else None))
        except Exception:
            cropped_cards.append(crop)
        if did_crop:
            notes.append(f"{p.name}: కార్డ్ అంచుల వరకు కట్ చేశాను")
    if not info:
        raise AadhaarReadError(
            "ఆధార్ QR కోడ్ చదవలేకపోయాను. QR ఉన్న వైపు స్పష్టమైన ఫోటో (ఫోకస్, వెలుతురు) పెట్టండి, "
            "లేదా ఎంట్రీ ఫారం లో వివరాలు నింపండి")

    data = to_customer(info)
    num = info.get("uid", "") if valid_aadhaar(info.get("uid", "")) else ""
    data["aadhaar_no"] = num or ocr_aadhaar_number(cropped_cards, data.get("aadhaar_last4", ""))
    if not data["aadhaar_no"]:
        notes.append("ఆధార్ నంబర్ ఫోటో నుంచి చదవలేకపోయాను - పోర్టల్ లో మీరు టైప్ చేయండి")
    if service:
        data["service"] = service
    if extra:
        data.update({k: v for k, v in extra.items() if v})
    files = data.setdefault("files", {})

    # ఆధార్ అప్‌లోడ్: కట్ చేసిన ముందు + వెనక ఒకే JPG
    tmp_paths = []
    for i, im in enumerate(cropped_cards):
        tp = folder / f"_card_{i}.jpg"
        im.save(tp, quality=92)
        tmp_paths.append(tp)
    try:
        combine_for_upload(tmp_paths, folder / "aadhaar.jpg")
    finally:
        for tp in tmp_paths:
            tp.unlink(missing_ok=True)
    files["aadhaar"] = "aadhaar.jpg"

    # కస్టమర్ ఫోటో: ముఖం మధ్యలో పాస్‌పోర్ట్ సైజ్
    photo_done = False
    def _safe_face(im, from_card=False):
        try:
            return it.crop_face(im, specs.get("photo"), strict=from_card, try_rotations=not from_card)
        except Exception:
            return None

    for p in photos:
        r = _safe_face(Image.open(p))
        if r:
            (folder / "photo_upload.jpg").write_bytes(r[1])
            notes.append(f"{p.name}: ముఖం మధ్యలో పాస్‌పోర్ట్ సైజ్ ({r[0].width}x{r[0].height}, {len(r[1]) // 1024}KB)")
            photo_done = True
            break
    if not photo_done and photos:  # ముఖం కనిపించలేదు -> సైజ్ మాత్రమే మార్చి
        spec = {**it.DEFAULT_PHOTO, **(specs.get("photo") or {})}
        im = ImageOps.pad(ImageOps.exif_transpose(Image.open(photos[0])).convert("RGB"),
                          (spec["width"], spec["height"]), Image.LANCZOS, color="white")
        (folder / "photo_upload.jpg").write_bytes(it.fit_jpeg(im, spec["max_kb"]))
        data["photo_warning"] = "కస్టమర్ ఫోటోలో ముఖం గుర్తించలేదు - సైజ్ మాత్రమే మార్చాను, ఒకసారి చూడండి"
        photo_done = True
    if not photo_done:  # వేరే ఫోటో లేదు -> ఆధార్ కార్డ్ మీద ఉన్న ఫోటో నుంచి
        for im in cropped_cards:
            try:
                r = _safe_face(it.mask_qr(im), from_card=True)
            except Exception:
                r = None
            if r:
                (folder / "photo_upload.jpg").write_bytes(r[1])
                data["photo_warning"] = ("కస్టమర్ ఫోటో లేదు - ఆధార్ కార్డ్ మీద ఫోటో నుంచి కట్ చేశాను "
                                         "(క్వాలిటీ తక్కువ, పోర్టల్ తిరస్కరించవచ్చు)")
                photo_done = True
                break
    if photo_done:
        files["photo"] = "photo_upload.jpg"
    else:
        data["photo_warning"] = "కస్టమర్ ఫోటో లేదు, ఆధార్ మీద ముఖం కూడా గుర్తించలేదు - photo.jpg వేయండి"

    for p in signs[:1]:
        try:
            _, sdata = it.crop_signature(Image.open(p), specs.get("signature"))
        except Exception:
            sdata = p.read_bytes()
        (folder / "signature_upload.jpg").write_bytes(sdata)
        files["signature"] = "signature_upload.jpg"
        notes.append(f"{p.name}: సంతకం చుట్టూ కట్ చేశాను")

    data["image_notes"] = notes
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
