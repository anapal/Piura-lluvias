// Writes _site/widget/rio.json, the one file that the phone widget "Río y lluvia Piura" asks of this site: the projection exactly as the advanced
// page defines it (PROJ, TAMX and the network are read from the page's own code, so both always use the same), PECHP's readings of Tambogrande,
// the hourly readings of the last days as a backup for SENAMHI's service, and the highest flow of each of the last 31 days.
// node scripts/widget_file.js _site   (called by refresh.py, after data.json)
const fs = require("fs"), vm = require("vm"), path = require("path"), out = process.argv[2], rd = f => fs.readFileSync(path.join(out, f), "utf8");
const page = rd("avanzado/index.html"), lit = name => { const m = page.match(new RegExp(`^const ${name} = (\\{[\\s\\S]*?\\});$`, "m")); if (!m) throw new Error("no " + name); return vm.runInNewContext("(" + m[1] + ")"); };
const PROJ = lit("PROJ"), TAMX = lit("TAMX"), NET = vm.runInNewContext(rd("avanzado/proj_net.js") + ";PROJ_NET");
const H = JSON.parse(rd("avanzado/rio_hist.json")), D = JSON.parse(rd("data.json")), rio = D.senamhi && D.senamhi.rio;
if (rio) require("../site/hoy/pechp.js").apply(rio, []);      // adds the readings taken from El Tiempo
const T = s => Date.parse(String(s).slice(0, 16) + ":00-05:00"), st = id => ((rio && rio.estaciones) || []).find(e => e.id === id) || {};
const join = (...L) => [...new Map(L.flat().map(p => [T(p[0]), p[1]])).entries()].sort((a, b) => a[0] - b[0]);
const all = {eguiguren: join(st("eguiguren").serie || [], H.eguiguren), nacara: join(st("nacara").serie || [], H.nacara), tambogrande: st("tambogrande").fuente ? join(st("tambogrande").serie) : []};
const last = (a, h) => a.filter(p => p[0] > a[a.length - 1][0] - h * 36e5), lima = t => new Date(t - 5 * 36e5).toISOString().slice(0, 10);
const days = a => { const m = new Map(); a.forEach(([t, q]) => m.set(lima(t), Math.max(m.get(lima(t)) || 0, q))); return [...m].sort().slice(-31); };
const csv = s => { const [h, ...L] = s.trim().split(/\r?\n/).map(l => l.split(",")), c = n => h.indexOf(n); return L.filter(l => l[c("variable")] === "flow" && l[c("quality")] === "ok" && +l[c("value")] > 0).map(l => [T(l[c("time_local")]), +l[c("value")]]); };
(async () => {
  let amo = [];                                                // Amotape, on the Chira: SENAMHI's hours as kept by Observatorio Río Piura (CC BY 4.0)
  try {
    const now = new Date(Date.now() - 5 * 36e5), ms = [new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - 1, 1)), now].map(d => d.toISOString().slice(0, 7));
    for (const m of ms) { const r = await fetch(`https://raw.githubusercontent.com/LuisEduardoValverdeRamos/observatorio-rio-piura/main/data/history/${m}/47E0B1DE.csv`, {signal: AbortSignal.timeout(20000)}); if (r.ok) amo.push(...csv(await r.text())); }
  } catch (e) { console.log("Amotape:", e.message); }
  const r1 = a => a.map(p => [p[0], Math.round(p[1] * 10) / 10]);
  const f = {v: 1, made: Date.now(), eguiguren: r1(last(all.eguiguren, 76)), nacara: r1(last(all.nacara, 76)), tambogrande: all.tambogrande.length ? r1(last(all.tambogrande, 76)) : [],
    days: {eguiguren: r1(days(all.eguiguren)), nacara: r1(days(all.nacara)), amotape: r1(days(amo))}, PROJ, TAMX, NET};
  fs.mkdirSync(path.join(out, "widget"), {recursive: true}); fs.writeFileSync(path.join(out, "widget/rio.json"), JSON.stringify(f)); console.log("widget/rio.json", JSON.stringify(f).length, "bytes");
})().catch(e => { console.error(e); process.exit(1); });
