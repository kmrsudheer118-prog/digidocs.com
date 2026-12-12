/* NETZONE print engine v3 – builds the exact PDF that goes to the printer.
 * PDF pages stay vector (sharp text). Photos / edited pages are embedded as JPEG.
 * Works in the browser (window.NZCompose) and in Node (tests). */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.NZCompose = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  // Keep in sync with functions/pricing.js (this copy only shows the estimate).
  const PRICE_PER_SHEET_PAISE = 500;
  const CHARGE_PER_SIDE = false;

  const MM = 72 / 25.4;
  const PAPER_MM = { a4: [210, 297], a5: [148, 210], letter: [215.9, 279.4] };
  const MARGIN_MM = 6, GUTTER_MM = 4;
  const CARD_MM = [85.6, 54];           // ID card (Aadhaar / PAN / ATM) size

  function priceJob({ printPages, sides, copies, duplex }) {
    const sheetsPerCopy = duplex === "duplex" ? printPages / 2 : printPages;
    const sheets = sheetsPerCopy * copies;
    const amount = (CHARGE_PER_SIDE ? sides * copies : sheets) * PRICE_PER_SHEET_PAISE;
    return { sheets, amount };
  }

  function sheetSize(paper, orientation) {
    const [w, h] = PAPER_MM[paper] || PAPER_MM.a4;
    return orientation === "landscape" ? [h * MM, w * MM] : [w * MM, h * MM];
  }

  function perSheetCount(per) { return per === "id" ? 2 : Number(per) || 1; }

  // Slots on one sheet (PDF coordinates, y up). Filled top-left first.
  function slots(W, H, per) {
    const m = MARGIN_MM * MM, g = GUTTER_MM * MM;
    if (per === "id") {
      const cw = CARD_MM[0] * MM, ch = CARD_MM[1] * MM, top = 22 * MM, gap = 18 * MM;
      const x = (W - cw) / 2;
      return [{ x, y: H - top - ch, w: cw, h: ch }, { x, y: H - top - 2 * ch - gap, w: cw, h: ch }];
    }
    let cols = 1, rows = 1;
    const n = Number(per);
    if (n === 2) { if (W > H) cols = 2; else rows = 2; }
    if (n === 3) { if (W > H) cols = 3; else rows = 3; }
    if (n === 4) { cols = 2; rows = 2; }
    const cw = (W - 2 * m - (cols - 1) * g) / cols, ch = (H - 2 * m - (rows - 1) * g) / rows;
    const out = [];
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) out.push({ x: m + c * (cw + g), y: H - m - (r + 1) * ch - r * g, w: cw, h: ch });
    return out;
  }

  // Draw one item (embedded page or image) into a box.
  // pageRotate: PDF /Rotate (clockwise). userRot: extra clockwise rotation chosen by customer.
  function drawItem(PDFLib, sheet, obj, w, h, pageRotate, userRot, zoom, box, noAuto) {
    const norm = a => ((a % 360) + 360) % 360;
    let theta = norm(360 - norm(pageRotate) - norm(userRot));       // pdf-lib rotates counter-clockwise
    let vw = theta % 180 ? h : w, vh = theta % 180 ? w : h;
    if (!norm(userRot) && !noAuto && (vw > vh) !== (box.w > box.h) && Math.abs(vw - vh) > 1) {   // auto-rotate to fill the slot
      theta = norm(pageRotate) % 180 ? 0 : norm(theta + 270);
      [vw, vh] = [vh, vw];
    }
    const z = Math.min(3, Math.max(0.3, Number(zoom) || 1));
    const s = Math.min(box.w / vw, box.h / vh) * z;
    const bx = box.x + (box.w - vw * s) / 2, by = box.y + (box.h - vh * s) / 2;
    const off = { 0: [0, 0], 90: [h * s, 0], 180: [w * s, h * s], 270: [0, w * s] }[theta];
    const clip = z > 1.001;
    if (clip) sheet.pushOperators(PDFLib.pushGraphicsState(), PDFLib.rectangle(box.x, box.y, box.w, box.h), PDFLib.clip(), PDFLib.endPath());
    const o = { x: bx + off[0], y: by + off[1], rotate: PDFLib.degrees(theta) };
    if (obj.kind === "page") sheet.drawPage(obj.ref, { ...o, xScale: s, yScale: s });
    else sheet.drawImage(obj.ref, { ...o, width: w * s, height: h * s });
    if (clip) sheet.pushOperators(PDFLib.popGraphicsState());
  }

  /* srcDoc : PDFLib.PDFDocument holding all uploaded PDF pages (may be null if only photos)
   * items  : in print order, each
   *          { type:"pdf", index, rot, zoom }            – vector page from srcDoc
   *          { type:"img", jpg:Uint8Array, rot, zoom, noAuto } – photo or edited page (edits already applied)
   * opts   : { perSheet: 1|2|3|4|"id", paper, orientation, duplex }
   * returns { bytes, printPages, sides } – ONE copy (copies are made by the printer). */
  async function composePrint(PDFLib, srcDoc, items, opts) {
    if (!items.length) throw Error("Choose at least one page.");
    const out = await PDFLib.PDFDocument.create();
    out.setTitle("NETZONE print job"); out.setProducer("NETZONE Auto Print"); out.setCreator("NETZONE Auto Print");
    const [W, H] = sheetSize(opts.paper, opts.orientation);
    const boxes = slots(W, H, opts.perSheet);
    const per = boxes.length;

    // Embed everything first
    const pdfItems = items.filter(i => i.type === "pdf");
    const pages = pdfItems.map(i => srcDoc.getPage(i.index));
    const bbs = pages.map(p => { const c = p.getCropBox(); return { left: c.x, bottom: c.y, right: c.x + c.width, top: c.y + c.height }; });
    const embPages = pages.length ? await out.embedPages(pages, bbs) : [];
    const resolved = new Map();
    pdfItems.forEach((it, k) => resolved.set(it, { kind: "page", ref: embPages[k], w: embPages[k].width, h: embPages[k].height, pageRotate: pages[k].getRotation().angle }));
    const imgCache = new Map();
    for (const it of items.filter(i => i.type === "img")) {
      let img = imgCache.get(it.jpg);
      if (!img) { img = await out.embedJpg(it.jpg); imgCache.set(it.jpg, img); }
      resolved.set(it, { kind: "image", ref: img, w: img.width, h: img.height, pageRotate: 0 });
    }

    let sheet = null;
    items.forEach((it, i) => {
      const slot = i % per;
      if (slot === 0) sheet = out.addPage([W, H]);
      const r = resolved.get(it);
      drawItem(PDFLib, sheet, r, r.w, r.h, r.pageRotate, it.rot || 0, it.zoom || 1, boxes[slot], !!it.noAuto);
    });
    const sides = out.getPageCount();
    // Double side: pad to an even page count so the next copy starts on a fresh sheet.
    if (opts.duplex === "duplex" && sides % 2) out.addPage([W, H]);
    return { bytes: await out.save(), printPages: out.getPageCount(), sides };
  }

  return { priceJob, composePrint, sheetSize, perSheetCount, PRICE_PER_SHEET_PAISE, CHARGE_PER_SIDE, PAPER_MM };
});
