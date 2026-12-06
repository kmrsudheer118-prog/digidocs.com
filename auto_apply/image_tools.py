"""
ఫోటోలు ఆటోమేటిక్‌గా crop / సరి చేయడం (అప్‌లోడ్ ముందు).

- crop_document : టేబుల్ మీద ఫోన్‌తో తీసిన ఆధార్ కార్డ్ / పేపర్ -> బయటి భాగం కట్, వంకర సరి (perspective).
- crop_face     : కస్టమర్ ఫోటో -> ముఖం మధ్యలో పాస్‌పోర్ట్ సైజ్ (పోర్టల్ కి కావాల్సిన pixels, KB లోపు).
- crop_signature: తెల్ల కాగితం మీద సంతకం -> సంతకం చుట్టూ కట్, సైజ్ కి.
- fit_jpeg      : ఇచ్చిన KB లోపు JPG.

Command line test:
    python image_tools.py card  in.jpg out.jpg
    python image_tools.py face  in.jpg out.jpg [width height max_kb]
    python image_tools.py sign  in.jpg out.jpg [width height max_kb]
"""
from __future__ import annotations

import io
import sys

import cv2
import numpy as np
from PIL import Image, ImageOps

DEFAULT_PHOTO = {"width": 413, "height": 531, "max_kb": 200}   # 35x45mm @300dpi
DEFAULT_SIGN = {"width": 354, "height": 157, "max_kb": 50}


# --------------------------------------------------------------------------- #
# PIL <-> OpenCV
# --------------------------------------------------------------------------- #
def to_cv(img: Image.Image) -> np.ndarray:
    return cv2.cvtColor(np.array(ImageOps.exif_transpose(img).convert("RGB")), cv2.COLOR_RGB2BGR)


def to_pil(arr: np.ndarray) -> Image.Image:
    return Image.fromarray(cv2.cvtColor(arr, cv2.COLOR_BGR2RGB))


def fit_jpeg(img: Image.Image, max_kb: int) -> bytes:
    img = img.convert("RGB")
    for _ in range(6):
        for q in (92, 85, 75, 65, 55, 45, 35):
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=q, optimize=True)
            if buf.tell() <= max_kb * 1024:
                return buf.getvalue()
        img = img.resize((int(img.width * 0.85), int(img.height * 0.85)), Image.LANCZOS)
    return buf.getvalue()


# --------------------------------------------------------------------------- #
# Document / card crop
# --------------------------------------------------------------------------- #
def _order(pts: np.ndarray) -> np.ndarray:
    pts = pts.reshape(4, 2).astype("float32")
    s, d = pts.sum(1), np.diff(pts, axis=1).ravel()
    return np.array([pts[s.argmin()], pts[d.argmin()], pts[s.argmax()], pts[d.argmax()]], dtype="float32")


def _find_quad(arr: np.ndarray):
    h, w = arr.shape[:2]
    scale = 1000 / max(h, w)
    small = cv2.resize(arr, (int(w * scale), int(h * scale)))
    gray = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    area_img = small.shape[0] * small.shape[1]
    best = None
    for edges in (cv2.Canny(gray, 40, 120), cv2.Canny(gray, 20, 60),
                  cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]):
        edges = cv2.dilate(edges, np.ones((5, 5), np.uint8), iterations=2)
        cnts, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in sorted(cnts, key=cv2.contourArea, reverse=True)[:5]:
            area = cv2.contourArea(c)
            if not (0.12 * area_img < area < 0.97 * area_img):
                continue
            peri = cv2.arcLength(c, True)
            approx = cv2.approxPolyDP(c, 0.02 * peri, True)
            if len(approx) != 4:  # మూలలు గుండ్రంగా ఉన్న PVC కార్డ్ -> minAreaRect
                rect = cv2.boxPoints(cv2.minAreaRect(c))
                if area / max(cv2.contourArea(rect), 1) < 0.85:
                    continue
                approx = rect
            if best is None or area > best[0]:
                best = (area, np.array(approx, dtype="float32").reshape(4, 2) / scale)
        if best:
            break
    return None if best is None else best[1]


def crop_document(img: Image.Image) -> tuple[Image.Image, bool]:
    """(cropped, ఏమైనా కట్ చేశామా). కార్డ్ అంచులు కనిపించకపోతే (ఇప్పటికే స్కాన్ లాంటిది) అలాగే ఇస్తుంది."""
    arr = to_cv(img)
    quad = _find_quad(arr)
    if quad is None:
        return to_pil(_trim_margins(arr)), False
    tl, tr, br, bl = _order(quad)
    wdt = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
    hgt = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
    if min(wdt, hgt) < 150:
        return to_pil(arr), False
    dst = np.array([[0, 0], [wdt - 1, 0], [wdt - 1, hgt - 1], [0, hgt - 1]], dtype="float32")
    warped = cv2.warpPerspective(arr, cv2.getPerspectiveTransform(np.array([tl, tr, br, bl]), dst), (wdt, hgt))
    m = max(2, int(min(wdt, hgt) * 0.015))  # అంచుల దగ్గర టేబుల్ రంగు గీతలు రాకుండా
    return to_pil(warped[m:hgt - m, m:wdt - m]), True


def _trim_margins(arr: np.ndarray) -> np.ndarray:
    """స్కాన్ చుట్టూ ఉన్న ఖాళీ తెల్ల భాగం తీసేయడం."""
    gray = cv2.cvtColor(arr, cv2.COLOR_BGR2GRAY)
    mask = gray < 235
    if mask.mean() < 0.01:
        return arr
    ys, xs = np.where(mask)
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    pad = 10
    return arr[max(0, y0 - pad):y1 + pad, max(0, x0 - pad):x1 + pad]


def mask_qr(img: Image.Image) -> Image.Image:
    """QR కోడ్ ని తెల్లగా చేయడం (ముఖం వెతికేటప్పుడు QR ని ముఖం అనుకోకుండా)."""
    import zxingcpp

    out = img.copy()
    arr = np.array(out.convert("RGB"))
    for r in zxingcpp.read_barcodes(img, try_rotate=True):
        pos = r.position
        pts = np.array([[pos.top_left.x, pos.top_left.y], [pos.top_right.x, pos.top_right.y],
                        [pos.bottom_right.x, pos.bottom_right.y], [pos.bottom_left.x, pos.bottom_left.y]], np.int32)
        c = pts.mean(0)
        pts = ((pts - c) * 1.15 + c).astype(np.int32)  # quiet zone కూడా
        cv2.fillPoly(arr, [pts], (255, 255, 255))
    return Image.fromarray(arr)


def upright(img: Image.Image, qr_angle: int | None = None) -> Image.Image:
    """QR దిశ తెలిస్తే దాని ప్రకారం, లేకపోతే ముఖం కనిపించే దిశకి తిప్పడం."""
    if qr_angle:
        return img.rotate(qr_angle, expand=True)
    for ang in (0, 90, 270, 180):
        cand = img.rotate(ang, expand=True) if ang else img
        if _faces(to_cv(cand)):
            return cand
    if img.height > img.width * 1.2 and img.width < 1500:  # నిలువు కార్డ్ -> అడ్డంగా
        return img.rotate(90, expand=True)
    return img


# --------------------------------------------------------------------------- #
# Face / photo crop
# --------------------------------------------------------------------------- #
_CASCADES = None


def _faces(arr: np.ndarray) -> list:
    global _CASCADES
    if _CASCADES is None:
        if not hasattr(cv2, "CascadeClassifier"):  # OpenCV 5 -> ముఖం గుర్తింపు లేదు, crop లేకుండా ముందుకు
            print("⚠ OpenCV 5 ఇన్‌స్టాల్ అయ్యింది - ముఖం crop పని చేయదు. install_windows.bat మళ్ళీ రన్ చేయండి.")
            _CASCADES = []
        else:
            _CASCADES = [cv2.CascadeClassifier(cv2.data.haarcascades + n) for n in
                         ("haarcascade_frontalface_default.xml", "haarcascade_frontalface_alt2.xml")]
    if not _CASCADES:
        return []
    gray = cv2.cvtColor(arr, cv2.COLOR_BGR2GRAY)
    scale = 1.0
    if max(gray.shape) > 1600:  # పెద్ద ఫోన్ ఫోటో -> వేగం కోసం చిన్నది
        scale = 1600 / max(gray.shape)
        gray = cv2.resize(gray, None, fx=scale, fy=scale)
    min_side = max(30, min(gray.shape) // 25)

    def detect(cas, g):
        r, _, w = cas.detectMultiScale3(g, scaleFactor=1.1, minNeighbors=4,
                                        minSize=(min_side, min_side), outputRejectLevels=True)
        return [(tuple(int(v) for v in f), float(c)) for f, c in zip(r, w)]

    def iou(a, b):
        ax, ay, aw, ah = a
        bx, by, bw, bh = b
        ix, iy = max(0, min(ax + aw, bx + bw) - max(ax, bx)), max(0, min(ay + ah, by + bh) - max(ay, by))
        inter = ix * iy
        return inter / float(aw * ah + bw * bh - inter)

    # రెండు డిటెక్టర్లు ఒకే చోట ముఖం చూస్తేనే నమ్మడం (QR, డిజైన్ లను ముఖం అనుకోకుండా)
    for g in (gray, cv2.equalizeHist(gray)):
        d1, d2 = detect(_CASCADES[0], g), detect(_CASCADES[1], g)
        agreed = [(f, c1 + c2) for f, c1 in d1 for f2, c2 in d2 if iou(f, f2) > 0.4]
        if agreed:
            agreed.sort(key=lambda t: t[1], reverse=True)
            return [tuple(int(v / scale) for v in f) for f, _ in agreed]
    return []


_EYES = None


def _real_face(arr: np.ndarray, box, strict: bool) -> bool:
    """అక్షరాలు / డిజైన్ ని ముఖం అనుకోకుండా: చర్మం రంగు + కళ్ళు చెక్."""
    global _EYES
    x, y, w, h = box
    roi = arr[y:y + h, x:x + w]
    if roi.size == 0:
        return False
    ycc = cv2.cvtColor(roi, cv2.COLOR_BGR2YCrCb)
    skin = cv2.inRange(ycc, (0, 135, 85), (255, 180, 135)).mean() / 255
    if _EYES is None:
        _EYES = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_eye.xml")
    upper = cv2.cvtColor(roi[: h * 6 // 10], cv2.COLOR_BGR2GRAY)
    eyes = len(_EYES.detectMultiScale(upper, 1.1, 3, minSize=(max(8, w // 10), max(8, w // 10))))
    if strict:   # ఆధార్ కార్డ్ నుంచి: రెండూ ఉండాలి
        return skin >= 0.15 and eyes >= 1
    return skin >= 0.15 or eyes >= 1


def crop_face(img: Image.Image, spec: dict | None = None, strict: bool = False,
              try_rotations: bool = True) -> tuple[Image.Image, bytes] | None:
    """నిజమైన ముఖం కనిపిస్తే పాస్‌పోర్ట్ ఫోటో. కనిపించకపోతే None (తప్పు ఫోటో అప్‌లోడ్ కాకుండా).
    strict=True / try_rotations=False: ఆధార్ కార్డ్ మీద ఫోటో కోసం (అక్షరాలు ముఖంలా కనిపించకుండా)."""
    spec = {**DEFAULT_PHOTO, **(spec or {})}
    img = ImageOps.exif_transpose(img).convert("RGB")
    angles = (0, 90, 270, 180) if try_rotations else (0,)
    faces, arr = [], None
    for ang in angles:
        cand = img.rotate(ang, expand=True) if ang else img
        carr = to_cv(cand)
        good = [f for f in _faces(carr) if _real_face(carr, f, strict)]
        if good:
            img, arr, faces = cand, carr, good
            break
    if not faces:
        return None
    x, y, w, h = faces[0]
    ratio = spec["width"] / spec["height"]
    crop_h = h / 0.42                 # Haar బాక్స్ కనుబొమ్మ-గడ్డం; జుట్టు, భుజాలు కూడా రావాలి
    crop_w = crop_h * ratio
    cx, cy = x + w / 2, y + h / 2
    left, top = cx - crop_w / 2, cy - crop_h * 0.42
    H, W = arr.shape[:2]
    # బొమ్మ బయటికి వెళ్తే లోపలికి జరపడం, అయినా సరిపోకపోతే తెల్ల బ్యాక్‌గ్రౌండ్
    left = min(max(left, 0), max(W - crop_w, 0))
    top = min(max(top, 0), max(H - crop_h, 0))
    canvas = Image.new("RGB", (int(crop_w), int(crop_h)), "white")
    region = img.crop((int(left), int(top), int(min(left + crop_w, W)), int(min(top + crop_h, H))))
    canvas.paste(region, (0, 0))
    out = canvas.resize((spec["width"], spec["height"]), Image.LANCZOS)
    data = fit_jpeg(out, spec["max_kb"])
    return Image.open(io.BytesIO(data)), data


# --------------------------------------------------------------------------- #
# Signature crop
# --------------------------------------------------------------------------- #
def crop_signature(img: Image.Image, spec: dict | None = None) -> tuple[Image.Image, bytes]:
    spec = {**DEFAULT_SIGN, **(spec or {})}
    doc, _ = crop_document(img)
    arr = to_cv(doc)
    gray = cv2.cvtColor(arr, cv2.COLOR_BGR2GRAY)
    ink = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 31, 15)
    ink = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    b = max(4, int(min(ink.shape) * 0.04))  # అంచుల దగ్గర గీతలు (కాగితం అంచు) సంతకం కాదు
    ink[:b, :] = 0; ink[-b:, :] = 0; ink[:, :b] = 0; ink[:, -b:] = 0
    ys, xs = np.where(ink > 0)
    if len(xs) > 50:
        pad = 15
        arr = arr[max(0, ys.min() - pad):ys.max() + pad, max(0, xs.min() - pad):xs.max() + pad]
    sig = to_pil(arr)
    # తెల్ల బ్యాక్‌గ్రౌండ్ మధ్యలో, పోర్టల్ సైజ్
    canvas = Image.new("RGB", (spec["width"], spec["height"]), "white")
    sig.thumbnail((spec["width"] - 10, spec["height"] - 10), Image.LANCZOS)
    canvas.paste(sig, ((spec["width"] - sig.width) // 2, (spec["height"] - sig.height) // 2))
    data = fit_jpeg(canvas, spec["max_kb"])
    return Image.open(io.BytesIO(data)), data


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print(__doc__)
        sys.exit(1)
    mode, src, dst = sys.argv[1:4]
    nums = [int(v) for v in sys.argv[4:7]]
    spec = dict(zip(("width", "height", "max_kb"), nums)) if nums else None
    im = Image.open(src)
    if mode == "card":
        out, did = crop_document(im)
        out.save(dst, quality=90)
        print("కట్ చేశాను" if did else "అంచులు కనిపించలేదు - అలాగే ఉంచాను")
    elif mode == "face":
        r = crop_face(im, spec)
        if not r:
            print("ముఖం కనిపించలేదు")
            sys.exit(2)
        open(dst, "wb").write(r[1])
        print(f"పాస్‌పోర్ట్ ఫోటో: {r[0].size}, {len(r[1]) // 1024} KB")
    elif mode == "sign":
        o, data = crop_signature(im, spec)
        open(dst, "wb").write(data)
        print(f"సంతకం: {o.size}, {len(data) // 1024} KB")
