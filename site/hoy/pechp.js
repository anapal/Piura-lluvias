// Reads the flows of the Chira-Piura project (PECHP) from El Tiempo's public news feed. Shared by both pages and by the site's hourly update.
// Only two forms are read: a table with stations and hours, or one sentence that names a single station, flow, hour and date and credits PECHP.
// Anything else is skipped: no figure is guessed. Every reading keeps its article.
(function (G) {
  const FEED = "https://eltiempo.pe/wp-json/wp/v2/posts?search=PECHP&per_page=8&_fields=date,modified,link,content";
  const ST = [["nacara", /chulucanas|[ñn][áa]cara/i], ["tambogrande", /tambogrande/i], ["sanchez_cerro", /s[áa]nchez\s+cerro/i]];
  const MES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
  const ENT = {nbsp: " ", ndash: "-", mdash: "-", amp: "&", sup3: "³", aacute: "á", eacute: "é", iacute: "í", oacute: "ó", uacute: "ú", ntilde: "ñ"};
  const txt = h => h.replace(/<[^>]+>/g, " ").replace(/&#x([0-9a-f]+);/gi, (m, c) => String.fromCodePoint(parseInt(c, 16))).replace(/&#(\d+);/g, (m, c) => String.fromCodePoint(+c)).replace(/&(\w+);/g, (m, c) => ENT[c] ?? m).replace(/[\u2010-\u2015]/g, "-").replace(/[\s\u00a0\u202f]+/g, " ").trim();
  const station = s => { const f = ST.filter(x => x[1].test(s)); return f.length === 1 ? f[0][0] : null; };
  // "1.670", "1,872", "1 800": thousands; "822,1", "632.6": decimals. Any other form is not read.
  function num(s) {
    s = s.trim(); let v = null;
    if (/^\d{1,4}$/.test(s)) v = +s; else if (/^\d[., ]\d{3}$/.test(s)) v = +s.replace(/[., ]/, "");
    else if (/^\d{1,4}[.,]\d{1,2}$/.test(s)) v = +s.replace(",", "."); else if (/^\d\.\d{3},\d{1,2}$/.test(s)) v = +s.replace(".", "").replace(",", ".");
    else if (/^\d,\d{3}\.\d{1,2}$/.test(s)) v = +s.replace(",", "");
    return v !== null && v >= 1 && v <= 6000 ? v : null;
  }
  const UNIT = String.raw`(?:m\s?[³3]\s?\/\s?s|metros c[úu]bicos por segundo)`, cell = s => { const m = s.match(new RegExp(String.raw`^([\d., ]+?)\s*${UNIT}\.?$`, "i")); return m ? num(m[1]) : null; };
  // readings PECHP withdrew (COER's communiqué of 31 Dec 2026: debris at the gates and sediment in the sensor's well); older articles still carry them
  const OUT = new Set(["2026-12-31T08:00", "2026-12-31T09:00", "2026-12-31T10:00"].map(t => "sanchez_cerro" + t));
  const p2 = n => String(n).padStart(2, "0"), iso = (y, m, d, h) => new Date(Date.UTC(y, m - 1, d, h)).toISOString().slice(0, 16);   // hour 24 becomes 00:00 of the next day
  const hour = s => { const m = s.match(/^(\d{1,2})[:.](\d{2})(?:\s*(?:horas|hrs?\.?|h))?$/i); return m && m[2] === "00" && +m[1] <= 24 ? +m[1] : null; };
  function when(s, day) {                                      // "06:00", "06:00 horas" or "28/12 - 18:00"; without a date, the day of publication
    const m = s.match(/^(\d{1,2})\/(\d{1,2})(?:\/(\d{4}))?\s*-?\s*(.+)$/), h = hour(m ? m[4].trim() : s); if (h === null) return null;
    const [Y, M, D] = day.split("-").map(Number); if (!m) return iso(Y, M, D, h);
    if (+m[2] < 1 || +m[2] > 12 || +m[1] < 1 || +m[1] > 31) return null;
    return iso(m[3] ? +m[3] : +m[2] > M ? Y - 1 : Y, +m[2], +m[1], h);
  }
  function tables(html, day) {
    const out = [];
    for (const t of html.match(/<table[\s\S]*?<\/table>/gi) || []) {
      if (/colspan|rowspan/i.test(t)) continue;
      const R = (t.match(/<tr[\s\S]*?<\/tr>/gi) || []).map(r => (r.match(/<t[hd][\s\S]*?<\/t[hd]>/gi) || []).map(txt)), H = R[0] || [];
      if (R.slice(1).some(r => r.length !== H.length)) continue;
      if (/hora/i.test(H[0] || "")) { const S = H.map((h, i) => i ? station(h) : null); R.slice(1).forEach(r => { const w = when(r[0], day); if (w) r.forEach((c, i) => S[i] && cell(c) !== null && out.push([S[i], w, cell(c)])); }); }
      else if (/estaci/i.test(H[0] || "")) { const W = H.map((h, i) => i ? when(h, day) : null); R.slice(1).forEach(r => { const s = station(r[0]); if (s) r.forEach((c, i) => W[i] && cell(c) !== null && out.push([s, W[i], cell(c)])); }); }
    }
    return out;
  }
  function sentences(html) {
    const out = [];
    for (const p of html.replace(/<table[\s\S]*?<\/table>/gi, "").match(/<p[\s>][\s\S]*?<\/p>/gi) || []) for (const s of txt(p).replace(/([ap])\.\s?m\./gi, "$1m").split(/(?<=[^\d]\.)\s+(?=[A-ZÁÉÍÓÚÑ¿“])/)) {
      if (!/PECHP|Proyecto Especial Chira/i.test(s) || /podr[íi]a|prev[ée]|estima|proyect(?!o especial)|esperan?\b|llegar[íi]a|superar|umbral|senamhi|eguiguren|descarg|entre/i.test(s)) continue;
      const st = station(s), q = [...s.matchAll(new RegExp(String.raw`(\d[\d.,]*\d|\d)\s*${UNIT}`, "gi"))], d = [...s.matchAll(/\b(\d{1,2}) de (\w+)(?: de (\d{4}))/gi)], h = [...s.matchAll(/\b(\d{1,2}):(\d{2})\s*(horas|de la mañana|de la tarde|de la noche|am|pm)?/gi)];
      if (!st || q.length !== 1 || d.length !== 1 || h.length !== 1 || h[0][2] !== "00" || !h[0][3]) continue;
      const m = MES.indexOf(d[0][2].toLowerCase()) + 1, v = num(q[0][1]); let k = +h[0][1]; const u = h[0][3].toLowerCase(); if (!m || v === null || k > 24) continue;
      if (u !== "horas") { if (k < 1 || k > 12) continue; k = k % 12 + (/tarde|noche|pm/.test(u) ? 12 : 0); if (/noche/.test(u) && k === 12) continue; }
      out.push([st, iso(+d[0][3], m, +d[0][1], k), v]);
    }
    return out;
  }
  // posts of the feed → readings {st, t (Lima), q, url}; the skipped ones are listed in `no`
  function parse(posts) {
    const got = new Map(), no = [];
    for (const p of posts || []) {
      const c = (p.content && p.content.rendered) || "", day = String(p.date).slice(0, 10), pub = String(p.modified || p.date).slice(0, 16), url = String(p.link || "");
      if (!/PECHP|Proyecto Especial Chira/i.test(c) || !/^https:\/\/eltiempo\.pe\//.test(url)) continue;
      for (const [st, t, q] of [...tables(c, day), ...sentences(c)]) {
        const age = (Date.parse(day + "T00:00Z") - Date.parse(t + "Z")) / 36e5;
        if (t > pub || age > 72) { no.push([st, t, q, "hora posterior a la publicación o demasiado antigua", url]); continue; }
        if (OUT.has(st + t)) { no.push([st, t, q, "lectura retirada por el PECHP", url]); continue; }
        const k = st + t, a = got.get(k); if (!a) got.set(k, {st, t, q, url}); else if (a.q !== q) { a.bad = true; no.push([st, t, q, "dos artículos dan cifras distintas", url]); }
      }
    }
    return {ok: [...got.values()].filter(r => !r.bad).sort((a, b) => a.t < b.t ? -1 : a.t > b.t ? 1 : 0), no};
  }
  // adds the readings to a copied series [[time, flow]…]: the copied figure stays, and a jump that the neighbouring reading does not support is left out
  function merge(serie, R, no = []) {
    const m = new Map(serie.map(p => [p[0].slice(0, 16), p[1]]));
    for (const r of R) {
      if (m.has(r.t)) { if (m.get(r.t) !== r.q) no.push([r.st, r.t, r.q, `ya hay ${m.get(r.t)}`, r.url]); continue; }
      const T = Date.parse(r.t + "Z"), n = [...m].map(p => [Math.abs(Date.parse(p[0] + "Z") - T), p[1]]).sort((a, b) => a[0] - b[0])[0];
      if (n && n[0] <= 4 * 36e5 && Math.abs(r.q - n[1]) > Math.max(300, 0.4 * n[1])) { no.push([r.st, r.t, r.q, `salto frente a ${n[1]}`, r.url]); continue; }
      m.set(r.t, r.q);
    }
    return [...m].sort((a, b) => a[0] < b[0] ? -1 : 1);
  }
  // the readings kept so far and the new ones; for the same station and hour the new one stays
  const union = (A, B) => { const m = new Map([...A, ...B].filter(r => r && !OUT.has(r.st + r.t)).map(r => [r.st + r.t, r])); return [...m.values()].sort((a, b) => a.t < b.t ? -1 : a.t > b.t ? 1 : a.st < b.st ? -1 : 1); };
  // puts the readings into the river block of data.json (or a copy of it); true if some series changed
  function apply(rio, R = []) {
    if (!rio) return false;
    const L = rio.pechpAuto = union(rio.pechpAuto || [], R).filter(r => r && /^\d{4}-\d\d-\d\dT\d\d:\d\d$/.test(r.t) && typeof r.q === "number" && /^https:\/\/eltiempo\.pe\//.test(r.url)); let ch = false;
    const add = (o, st) => { const base = o.copia0 || (o.copia0 = o.serie); if (!base || !base.length) return; const s = merge(base, L.filter(r => r.st === st && r.t >= base[0][0])); if (s.length !== o.serie.length) ch = true; o.serie = s; };
    for (const e of rio.estaciones || []) if (e.id === "tambogrande" && e.fuente) { add(e, "tambogrande"); const p = e.serie.reduce((a, q) => q[1] > a[1] ? q : a); e.pico = {t: p[0], q: p[1]}; }
    if (rio.sanchezCerro) { const o = rio.scb0 || (rio.scb0 = {serie: rio.sanchezCerro}); add(o, "sanchez_cerro"); rio.sanchezCerro = o.serie; }
    return ch;
  }
  // the article a reading came from, or null if it was copied by hand
  const source = (rio, st, t) => ((rio && rio.pechpAuto) || []).find(r => r.st === st && r.t === String(t).slice(0, 16)) || null;
  async function load() {                                      // asked by the reader's browser; any failure leaves the readings of the site as they are
    const c = new AbortController(), tm = setTimeout(() => c.abort(), 15000);
    try { const r = await fetch(FEED, {signal: c.signal, credentials: "omit", referrerPolicy: "origin"}); if (!r.ok) throw new Error("HTTP " + r.status); return parse(await r.json()).ok; } catch (e) { console.warn("El Tiempo:", e.message); return []; } finally { clearTimeout(tm); }
  }
  const api = {FEED, num, when, parse, merge, union, apply, source, load};
  if (typeof module !== "undefined" && module.exports) module.exports = api; else G.Pechp = api;
})(typeof window !== "undefined" ? window : globalThis);
