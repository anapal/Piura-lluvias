// Used by refresh.py: posts of El Tiempo's feed and the readings kept so far (stdin) → all the readings, with the rejected ones (stdout)
const P = require("../site/hoy/pechp.js"), I = JSON.parse(require("fs").readFileSync(0, "utf8")), r = P.parse(I.posts);
process.stdout.write(JSON.stringify({ok: P.union(I.prev || [], r.ok), nuevas: r.ok.length, no: r.no}));
