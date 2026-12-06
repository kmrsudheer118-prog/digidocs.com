/* NETZONE auto edit – customer upload chesina photo ni chusi crop / bright / contrast / B&W
 * values ni automatic ga lekkapedutundi. Site lo unna item fields ({crop, bright, contrast, bw})
 * ne vadutundi, kabatti customer tarvata "Edit tools" lo maarchochu leda ↺ Reset cheyyochu.
 *
 *   const fix = nzAutoEdit(canvasOrImage);   // {crop, bright, contrast, bw, kind, changed}
 *   if (fix.changed) Object.assign(item, fix.edit);
 */
(function (global) {
  "use strict";
  const SIDE = 320; // analyse cheyyadaniki chinna copy (fast, phone lo kuda)

  function small(src) {
    const w = src.naturalWidth || src.width, h = src.naturalHeight || src.height;
    const k = Math.min(1, SIDE / Math.max(w, h));
    const cv = document.createElement("canvas");
    cv.width = Math.max(1, Math.round(w * k)); cv.height = Math.max(1, Math.round(h * k));
    const g = cv.getContext("2d", { willReadFrequently: true });
    g.drawImage(src, 0, 0, cv.width, cv.height);
    return { w: cv.width, h: cv.height, a: g.getImageData(0, 0, cv.width, cv.height).data };
  }
  const lum = (a, i) => 0.2126 * a[i] + 0.7152 * a[i + 1] + 0.0722 * a[i + 2];
  const sat = (a, i) => { const mx = Math.max(a[i], a[i + 1], a[i + 2]), mn = Math.min(a[i], a[i + 1], a[i + 2]); return mx ? (mx - mn) / mx : 0; };

  /* Document chuttu table / bed laanti background unte, adi teesesi crop box (0..1 fractions).
   * Document = background kanna clear ga bright ga undi, madhyalo pedda block ga untundi. */
  function findCrop(im) {
    const { w, h, a } = im, L = new Float32Array(w * h);
    for (let p = 0, i = 0; p < w * h; p++, i += 4) L[p] = lum(a, i);
    // background = image anchula (border) brightness
    const edge = [];
    const bw = Math.max(2, Math.round(Math.min(w, h) * 0.03));
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++)
      if (x < bw || y < bw || x >= w - bw || y >= h - bw) edge.push(L[y * w + x]);
    edge.sort((p, q) => p - q);
    const bg = edge[edge.length >> 1];
    // paper: background kanna konchem bright ga unna pixels (Otsu-laaga madhya threshold)
    const all = Array.from(L).sort((p, q) => p - q), p90 = all[Math.floor(all.length * 0.9)];
    if (p90 - bg < 40) return null; // background, paper oke laaga unnayi -> crop cheyyamu
    const thr = bg + (p90 - bg) * 0.5;
    const rows = new Float32Array(h), cols = new Float32Array(w);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (L[y * w + x] > thr) { rows[y]++; cols[x]++; }
    const span = (arr, n, len) => {
      // paper ekkuva unna lines (>=35%) - pedda block. Text lines valla vachhe chinna gaps (<8%) ni kalipestamu
      const gap = Math.max(2, Math.round(len * 0.08));
      let best = null, s = -1, last = -1;
      for (let i = 0; i <= len; i++) {
        const on = i < len && arr[i] / n >= 0.35;
        if (on) { if (s < 0 || i - last > gap) { s = i; } last = i; }
        if (s >= 0 && last >= s && (!best || last + 1 - s > best[1] - best[0])) best = [s, last + 1];
      }
      return best;
    };
    const ry = span(rows, w, h), rx = span(cols, h, w);
    if (!ry || !rx) return null;
    let [y0, y1] = ry, [x0, x1] = rx;
    const area = ((x1 - x0) * (y1 - y0)) / (w * h);
    if (area > 0.93 || area < 0.2) return null; // already full page, leda doubt -> crop vaddu
    // paper anchu lo table gita migalakunda konchem lopaliki (ink waste avvakunda). Document text anchu daaka undadu.
    const m = Math.max(1, Math.round(Math.min(w, h) * 0.006));
    x0 += m; y0 += m; x1 -= m; y1 -= m;
    return { x: x0 / w, y: y0 / h, w: (x1 - x0) / w, h: (y1 - y0) / h };
  }

  /* Site lo unna toneLUT tho match: out = ((v/255*b - .5)*c + .5)*255,
   * b = 1 + bright/100*0.6, c = 1 + contrast/100*0.85 */
  function toneFor(lo, hi, L, H) {
    lo /= 255; hi /= 255;
    const r = (H - 0.5) / (L - 0.5);
    let b = (0.5 * (1 - r)) / (hi - r * lo);
    if (!isFinite(b) || b <= 0) return { bright: 0, contrast: 0 };
    let c = (H - 0.5) / (hi * b - 0.5);
    if (!isFinite(c) || c <= 0) c = 1;
    const clamp = v => Math.max(-100, Math.min(100, Math.round(v)));
    return { bright: clamp(((b - 1) / 0.6) * 100), contrast: clamp(((c - 1) / 0.85) * 100) };
  }

  function nzAutoEdit(src) {
    const im = small(src);
    const crop = findCrop(im);
    const { w, h, a } = im;
    const x0 = crop ? Math.floor(crop.x * w) : 0, y0 = crop ? Math.floor(crop.y * h) : 0;
    const x1 = crop ? Math.ceil((crop.x + crop.w) * w) : w, y1 = crop ? Math.ceil((crop.y + crop.h) * h) : h;
    const hist = new Uint32Array(256); let n = 0, sSum = 0, lSum = 0;
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) {
      const i = (y * w + x) * 4, l = lum(a, i); hist[l | 0]++; lSum += l; sSum += sat(a, i); n++;
    }
    const pct = q => { let t = 0; for (let v = 0; v < 256; v++) { t += hist[v]; if (t >= n * q) return v; } return 255; };
    const lo = pct(0.02), hi = pct(0.97), avgSat = sSum / n, mean = lSum / n;
    const kind = avgSat < 0.15 ? "document" : "photo";

    let bright = 0, contrast = 0;
    if (kind === "document") {
      // paper ni white (~248) ki, text ni dark ki - paper already white & text dark aite emi maarchamu
      if (hi < 232 || lo > 45) ({ bright, contrast } = toneFor(lo, hi, 0.06, 0.975));
    } else if (mean < 95 && hi < 200) {
      // colour photo chikatiga unte matrame - mellaga bright, contrast konchem
      ({ bright, contrast } = toneFor(Math.min(lo, 40), hi, 0.03, 0.93));
      contrast = Math.min(contrast, 25);
    }
    if (Math.abs(bright) < 4) bright = 0;
    if (Math.abs(contrast) < 4) contrast = 0;
    const bw = kind === "document";
    const edit = { crop, bright, contrast, bw };
    return { kind, edit, changed: !!(crop || bright || contrast || bw), stats: { lo, hi, mean: Math.round(mean), avgSat: +avgSat.toFixed(3) } };
  }

  global.nzAutoEdit = nzAutoEdit;
})(typeof window !== "undefined" ? window : globalThis);
