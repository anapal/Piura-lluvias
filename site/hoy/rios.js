// Rivers and dams of the Chira and Piura: a drawn map (no tiles) and a diagram of the water's path. Used by /hoy/ and /avanzado/.
// Each page supplies the colours --ser (Piura), --chi (Chira), --sea, --land, --s1 and the styles of .geo and .flow.
const Rios = (() => {
const num = (x, y, n, r = 11) => `<circle cx="${x}" cy="${y}" r="${r}" style="fill:var(--ink);stroke:var(--bg);stroke-width:2"/><text x="${x}" y="${y + (r > 9 ? 5 : 4)}" text-anchor="middle" style="fill:var(--bg);font-weight:700;font-size:${r > 9 ? 14 : 12}px">${n}</text>`;
function drawGeo(box, G) {
  let last = 0;
  const draw = () => {
    const W = Math.max(280, Math.min(760, box.clientWidth)); if (Math.abs(W - last) < 2) return; last = W;
    const small = W < 520, x0 = -81.42, x1 = -79.42, y0 = -4.05, y1 = -5.93, k = W / (x1 - x0), H = Math.round((y0 - y1) * k);
    const P = p => [(p[0] - x0) * k, (y0 - p[1]) * k], pt = p => P(p).map(v => v.toFixed(1)).join(","), d = (l, z) => "M" + l.map(pt).join("L") + (z ? "Z" : "");
    const line = (L, c, w, x = "") => L.map(l => `<path d="${d(l)}" fill="none" style="stroke:${c};stroke-width:${w};stroke-linejoin:round;stroke-linecap:round;${x}"/>`).join("");
    const area = (l, c) => `<path d="${d(l, 1)}" style="fill:${c}"/>`;
    // arrow heads placed along a line, at shares of its length
    const arrows = (l, c, at) => { const q = l.map(P), s = [0]; for (let i = 1; i < q.length; i++) s.push(s[i - 1] + Math.hypot(q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1]));
      const on = t => { let i = 1; while (i < s.length - 1 && s[i] < t) i++; const f = (t - s[i - 1]) / (s[i] - s[i - 1] || 1); return [q[i - 1][0] + f * (q[i][0] - q[i - 1][0]), q[i - 1][1] + f * (q[i][1] - q[i - 1][1])]; }, z = small ? 6 : 8;
      return at.map(f => { const t = f * s[s.length - 1], a = on(Math.max(0, t - 9)), b = on(Math.min(s[s.length - 1], t + 9)), m = on(t), g = Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI;
        return `<path d="M${z},0L${-z * .7},${-z * .8}L${-z * .7},${z * .8}Z" transform="translate(${m[0].toFixed(1)} ${m[1].toFixed(1)}) rotate(${g.toFixed(0)})" style="fill:${c};stroke:var(--land);stroke-width:1.5"/>`; }).join(""); };
    const txt = (lon, lat, s, o = {}) => { const [x, y] = P([lon, lat]); return `<text class="${o.sea ? "halo w" : "halo"}" x="${x + (o.dx || 0)}" y="${y + (o.dy || 0)}" text-anchor="${o.a || "start"}" style="font-size:${o.s || (small ? 13 : 15)}px;font-weight:${o.b || 600};${o.c ? `fill:${o.c};` : ""}${o.sp ? `letter-spacing:${o.sp}px;` : ""}${o.i ? "font-style:italic;" : ""}">${s}</text>`; };
    const town = (lon, lat, s, o = {}) => { const [x, y] = P([lon, lat]), r = o.big ? 6 : 4; return `<rect x="${x - r}" y="${y - r}" width="${2 * r}" height="${2 * r}" rx="1.5" style="fill:var(--bg);stroke:var(--ink);stroke-width:2"/>` + txt(lon, lat, s, {dx: 10, dy: 5, b: o.big ? 700 : 600, s: o.big ? (small ? 16 : 20) : 0, ...o}); };
    // a number beside its place, joined to it by a short line
    const mark = (lon, lat, n, dx, dy) => { const [x, y] = P([lon, lat]); return `<line x1="${x}" y1="${y}" x2="${x + dx}" y2="${y + dy}" style="stroke:var(--ink);stroke-width:1.5"/><circle cx="${x}" cy="${y}" r="2.5" style="fill:var(--ink)"/>` + num(x + dx, y + dy, n, small ? 9 : 11); };
    const pw = small ? 3 : 4.5, tw = small ? 1.4 : 2, blue = "var(--ser)", grn = "var(--chi)", mt = (lon, lat, z) => { const [x, y] = P([lon, lat]); return `<path d="M${x - z},${y + z * .7}L${x},${y - z * .7}L${x + z},${y + z * .7}Z" style="fill:var(--mute);opacity:.28"/>`; };
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Mapa de los ríos Piura y Chira. El Chira baja de la frontera con el Ecuador, pasa por la presa Poechos, Sullana y Amotape y llega al océano Pacífico. El Piura baja de la sierra al este, pasa por Chulucanas, Tambogrande, la presa Los Ejidos y la ciudad de Piura, y sigue al sur hasta las lagunas del Bajo Piura. Un canal de riego une Poechos con el río Piura.">
      <rect width="${W}" height="${H}" style="fill:var(--sea)"/>${area(G.tierra, "var(--land)")}
      ${[[-79.62, -4.93], [-79.53, -5.06], [-79.68, -5.08], [-79.55, -5.32], [-79.49, -4.62], [-79.6, -4.5]].map((m, i) => mt(m[0], m[1], (small ? 9 : 17) - i % 3)).join("")}
      ${line(G.frontera, "var(--mute)", 1.5, "stroke-dasharray:2 5")}
      ${line(G.chiraAfl, grn, tw)}${line(G.piuraAfl, blue, tw)}${G.lagunas.map(l => area(l, blue)).join("")}${area(G.virrila, blue)}
      ${line(G.canal, "var(--ink)", small ? 1.8 : 2.4, "stroke-dasharray:6 4;stroke-linecap:butt")}
      ${line(G.chira, grn, pw)}${line(G.piura, blue, pw)}${line(G.bajo, blue, pw)}${line(G.salida, blue, tw, "stroke-dasharray:3 5")}
      ${area(G.poechos, grn)}${area(G.sanlorenzo, grn)}
      ${arrows(G.chira[0], grn, [.42, .8])}${arrows(G.chira[1], grn, [.62])}${arrows(G.piura[1], blue, [.2, .48, .72])}${arrows(G.bajo[0], blue, [.55])}${arrows(G.canal[0], "var(--ink)", [.5])}
      ${txt(-81.38, -5.42, small ? "OCÉANO" : "OCÉANO PACÍFICO", {sea: 1, c: "var(--mute)", b: 500, sp: 1, s: small ? 12 : 14})}${small ? txt(-81.38, -5.42, "PACÍFICO", {sea: 1, c: "var(--mute)", b: 500, sp: 1, s: 12, dy: 15}) : ""}
      ${txt(-80.29, -4.17, "ECUADOR", {c: "var(--mute)", b: 500, sp: 1, s: small ? 12 : 14})}${txt(-81.0, -4.42, "PERÚ", {c: "var(--mute)", b: 500, sp: 1, s: small ? 12 : 14})}${txt(-79.45, -5.0, small ? "SIERRA" : "SIERRA (montañas)", {a: "end", c: "var(--mute)", b: 500, sp: 1, s: small ? 12 : 14, dy: small ? -2 : 0})}
      ${txt(small ? -81.18 : -81.1, small ? -4.72 : -4.78, "RÍO CHIRA", {c: grn, b: 700})}${txt(-80.13, -5.33, "RÍO PIURA", {c: blue, b: 700, a: "middle"})}
      ${town(-80.6267, -5.1971, "Piura", {big: 1, dx: 13, dy: 12})}${town(-80.6874, -4.8901, "Sullana", {a: "end", dx: -9, dy: -7})}${town(-80.3424, -4.9353, "Tambogrande", {dx: -4, dy: small ? -9 : 21})}${town(-80.1609, -5.0965, "Chulucanas", {dx: 8, dy: small ? 15 : 18})}
      ${town(-81.015, -4.8815, "Amotape", {a: "middle", dx: 0, dy: 20})}${town(-81.1137, -5.0852, "Paita", {dx: 9})}${small ? "" : town(-80.8223, -5.5575, "Sechura", {a: "end", dx: -10})}${small ? "" : town(-80.6761, -5.2655, "Catacaos", {a: "end", dx: -10})}
      ${mark(-80.51, -4.668, 1, small ? -20 : -34, small ? -10 : -16)}${mark(-80.185, -4.705, 2, small ? 18 : 34, small ? 2 : 8)}${mark(-80.705, -4.894, 3, small ? -4 : -8, small ? 21 : 34)}${mark(-80.6143, -5.1565, 4, small ? -20 : 38, small ? -4 : -12)}${mark(...G.canal[0][Math.round(G.canal[0].length * .3)], 5, small ? 20 : 36, small ? 4 : 6)}${mark(-80.65, -5.52, 6, small ? 22 : 38, 0)}${small ? "" : txt(-80.58, -5.72, "Laguna La Niña", {dx: 4, i: 1, b: 500, s: 14})}
    </svg>`;
  };
  draw(); new ResizeObserver(draw).observe(box);
}
function drawFlow(box) {
  const A = 88, B = 272, w = 150, B_ = "var(--ser)", C_ = "var(--chi)";
  const arrow = (x, y1, y2, c) => `<line x1="${x}" x2="${x}" y1="${y1}" y2="${y2 - 8}" style="stroke:${c};stroke-width:5"/><path d="M${x - 8},${y2 - 10}h16l-8,10Z" style="fill:${c}"/>`;
  const card = (x, y, h, lines, o = {}) => `<rect x="${x - w / 2}" y="${y}" width="${w}" height="${h}" rx="${o.dam ? 3 : 10}" style="fill:${o.fill || "var(--bg)"};stroke:${o.st || "var(--ink)"};stroke-width:${o.dam || o.big ? 2.5 : 1.5}"/>` +
    lines.map((t, i) => `<text x="${x + (o.n ? 11 : 0)}" y="${y + (h - lines.length * 16) / 2 + 13 + i * 16}" text-anchor="middle" style="font-size:${i || o.all ? 12.5 : 14.5}px;font-weight:${i || o.all ? 400 : 700}">${t}</text>`).join("") + (o.n ? num(x - w / 2 + 15, y + h / 2, o.n) : "");
  const wave = (x, y) => `<rect x="${x - w / 2}" y="${y}" width="${w}" height="34" rx="4" style="fill:var(--sea);stroke:var(--line)"/><text x="${x}" y="${y + 22}" text-anchor="middle" style="font-size:14.5px;font-weight:700">Océano Pacífico</text>`;
  const note = (x, y, t, a = "start") => `<text x="${x}" y="${y}" text-anchor="${a}" style="font-size:12.5px">${t}</text>`;
  box.innerHTML = `<svg viewBox="0 0 360 652" role="img" aria-label="Esquema en dos columnas. Río Chira: lluvia en la sierra del Ecuador y de Ayabaca, presa Poechos, agua del Chipillico desde la presa San Lorenzo, presa Sullana, Amotape y océano. Río Piura: lluvia en la sierra de Morropón y Huancabamba, Chulucanas, Tambogrande, presa Los Ejidos, ciudad de Piura, Bajo Piura, lagunas y, en crecidas, el océano. Un canal de riego va de Poechos al río Piura antes de Los Ejidos.">
    <text x="${A}" y="20" text-anchor="middle" style="font-size:18px;font-weight:700;fill:${C_}">RÍO CHIRA</text><text x="${B}" y="20" text-anchor="middle" style="font-size:18px;font-weight:700;fill:${B_}">RÍO PIURA</text>
    ${arrow(A, 76, 150, C_)}${arrow(A, 206, 390, C_)}${arrow(A, 436, 480, C_)}${arrow(A, 520, 604, C_)}
    ${arrow(B, 76, 106, B_)}${arrow(B, 144, 180, B_)}${arrow(B, 218, 300, B_)}${arrow(B, 346, 372, B_)}${arrow(B, 412, 438, B_)}${arrow(B, 484, 510, B_)}
    <line x1="${B}" x2="${B}" y1="556" y2="596" style="stroke:${B_};stroke-width:3;stroke-dasharray:4 5"/><path d="M${B - 7},594h14l-7,10Z" style="fill:${B_}"/>
    <path d="M${A + w / 2},188H180V262H${B - 12}" fill="none" style="stroke:var(--ink);stroke-width:2.5;stroke-dasharray:6 4"/><path d="M${B - 14},255v14l11,-7Z" style="fill:var(--ink)"/>
    ${card(A, 32, 44, ["Lluvia en la sierra de", "Ayabaca y del Ecuador"], {all: 1, fill: "var(--panel)", st: "var(--line)"})}${card(B, 32, 44, ["Lluvia en la sierra de", "Morropón y Huancabamba"], {all: 1, fill: "var(--panel)", st: "var(--line)"})}
    ${card(A, 150, 56, ["Presa Poechos", "guarda agua", "del Chira"], {dam: 1, n: 1, st: C_})}
    <line x1="66" x2="78" y1="305" y2="305" style="stroke:${C_};stroke-width:3"/><path d="M76,298v14l9,-7Z" style="fill:${C_}"/><rect x="2" y="268" width="64" height="74" rx="3" style="fill:var(--bg);stroke:${C_};stroke-width:2.5"/>${num(34, 285, 2)}${["Presa San", "Lorenzo"].map((s, i) => `<text x="34" y="${313 + i * 16}" text-anchor="middle" style="font-size:12.5px;font-weight:700">${s}</text>`).join("")}
    ${card(A, 390, 46, ["Presa Sullana", "desvía para riego"], {dam: 1, n: 3, st: C_})}${card(A, 480, 40, ["Sullana y Amotape"])}
    ${card(B, 106, 38, ["Chulucanas"])}${card(B, 180, 38, ["Tambogrande"])}
    ${card(B, 300, 46, ["Presa Los Ejidos", "desvía para riego"], {dam: 1, n: 4, st: B_})}${card(B, 372, 40, ["Ciudad de Piura"], {big: 1, fill: "var(--s1)"})}
    ${card(B, 438, 46, ["Bajo Piura", "Catacaos, La Arena"])}${card(B, 510, 46, ["Lagunas Ramón", "y Ñapique"], {n: 6, st: B_})}
    ${note(B + 8, 166, "10 a 36 horas")}${note(B + 8, 240, "5 a 18 horas")}${num(180, 226, 5)}${note(186, 284, "canal de riego")}${note(B + 10, 580, "en crecidas")}
    ${wave(A, 604)}${wave(B, 604)}
  </svg>`;
}
// base: path from the page to this folder
function show(base, geo, flow) {
  drawFlow(flow);
  return fetch(base + "rios.json").then(r => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); }).then(G => drawGeo(geo, G))
    .catch(e => { console.error(e); geo.innerHTML = `<p class="sub" style="padding:14px">No se pudo cargar el mapa. El esquema explica lo mismo.</p>`; });
}
return {show};
})();
