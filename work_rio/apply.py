"""Rebuild the rio block of senamhi_manual.json from the hourly files (run with -I from the repo root)."""
import json, collections, datetime as dt, subprocess
now = subprocess.check_output(["bash", "-c", "TZ=America/Lima date +%Y-%m-%dT%H:%M"]).decode().strip()
p = "scripts/senamhi_manual.json"; d = json.load(open(p), object_pairs_hook=collections.OrderedDict)
def build(f):
    s = json.load(open(f)); last = dt.datetime.fromisoformat(s[-1][0]); t0 = last - dt.timedelta(hours=48)
    ser = [[t, v] for t, v in s if dt.datetime.fromisoformat(t) >= t0 and dt.datetime.fromisoformat(t).hour % 3 == 0]
    if ser[-1][0] != s[-1][0]: ser.append(s[-1])
    win = [x for x in s if dt.datetime.fromisoformat(x[0]) >= last - dt.timedelta(hours=86)]
    pk = max(win, key=lambda x: x[1]); return ser, {"t": pk[0], "q": pk[1]}
F = {"eguiguren": "work_rio/egu_20261210_rev.json", "tambogrande": "work_rio/tam_20261214.json", "nacara": "work_rio/nac_20261205.json"}
for e in d["rio"]["estaciones"]:
    e["serie"], e["pico"] = build(F[e["id"]]); print(e["id"], e["serie"][-1], e["pico"])
d["rio"]["leido_lima"] = now
json.dump(d, open(p, "w"), ensure_ascii=False, indent=2); open(p, "a").write("\n"); print("leido", now)
# hourly history read by the advanced page, from 1 November; the part before our own files comes from the public repository
# observatorio-rio-piura by Luis Valverde Ramos (SENAMHI data, CC BY 4.0)
B = json.load(open("work_rio/hist_202611.json"))
H = {k: B[k] + [x for x in json.load(open(f)) if not B[k] or x[0] > B[k][-1][0]] for k, f in F.items()}
json.dump(H, open("site/avanzado/rio_hist.json", "w"), separators=(",", ":"))
