#!/usr/bin/env python3
"""Build data.json (and optional images) for the "Lluvia en Piura" dashboard.

Open sources, no API keys:
  - ECMWF open data: IFS ENS probability products, 0.25 deg (CC BY 4.0)
  - GloFAS v4 river discharge (Copernicus CEMS) via the Open-Meteo Flood API (CC BY 4.0)
  - NOAA GOES-19 ABI band 13 (10.3 um) cloud-top brightness temperature (public domain)
  - UDEP (ECRMM) weather radar: link only by default; embed only with permission
  - Piura airport (SPUR) hourly METAR via NOAA's Aviation Weather Center (public domain)
  - SENAMHI open OGC services (IDESEP GeoServer, declared "acceso libre" on SENAMHI's
    interoperability platform): 24 h rain warning, very-short-term rain warning
    (nowcasting) and active hydrological warnings
The national SENAMHI avisos, the ENFEN status and the river flow readings come from
senamhi_manual.json, edited by hand after verification.

Usage:  python3 refresh.py OUTDIR
Environment (all optional):
  UDEP_MODE     link | live (hotlink UDEP's own image; permission obtained 18 Dec 2026; workflow default)
                | snapshot (copy image into OUTDIR; private previews only)
  PREVIOUS_URL  base URL of the published site; its data.json is used to carry over
                the last good data for any source that fails in this run
  PREVIOUS_FILE local path of a previous data.json (same purpose, for testing)
  FORCE_FAIL    comma-separated source names to fail on purpose (testing)
"""
import base64, io, json, math, os, re, sys, time, urllib.parse, urllib.request, datetime as dt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else "out"
os.makedirs(OUT, exist_ok=True)
WORK = os.path.join(OUT, "_work"); os.makedirs(WORK, exist_ok=True)
UTC = dt.timezone.utc
LIMA = dt.timezone(dt.timedelta(hours=-5))
NOW = dt.datetime.now(UTC)
UDEP_MODE = os.environ.get("UDEP_MODE", "link").strip().lower()
FORCE_FAIL = {s.strip() for s in os.environ.get("FORCE_FAIL", "").split(",") if s.strip()}
UA = {"User-Agent": "lluvia-piura-dashboard/2.0 (+public-interest, non-commercial)"}

EXT = {"lon0": -81.6, "lon1": -78.9, "lat0": -6.5, "lat1": -3.4}
CITY = (-5.194, -80.632)                      # Piura city centre (Plaza de Armas, approx.)
ARCHIVE_DAYS = 35                             # days of airport rain kept for the forecast check (advanced page)
BASIN = {"lat0": -5.6, "lat1": -4.9, "lon0": -80.25, "lon1": -79.5}   # rectangular proxy of the upper basin
TOWNS = [
    ["Piura", -5.194, -80.632], ["Sullana", -4.903, -80.685], ["Paita", -5.089, -81.114],
    ["Talara", -4.577, -81.272], ["Chulucanas", -5.092, -80.162], ["Morropón", -5.187, -79.971],
    ["Sechura", -5.557, -80.822], ["Ayabaca", -4.639, -79.716], ["Canchaque", -5.374, -79.606],
    ["Máncora", -4.106, -81.047],
]
RIVER_CELL = (-5.175, -80.675)               # GloFAS 0.05 deg cell carrying the main channel at the city
# 24 h windows always run 07:00-07:00 Lima (12-12 UTC), so each one contains the afternoon and night of its day.
STEPS_12UTC = ["0-24", "24-48", "48-72", "72-96", "96-120"]      # for the 12 UTC run
STEPS_00UTC = ["12-36", "36-60", "60-84", "84-108", "108-132"]  # for the 00 UTC run
ECMWF_PARAMS = ["tpg1", "tpg10", "tpg20", "tpg50"]

result = {"schema": 2, "generated_utc": NOW.isoformat(timespec="minutes"), "extent": EXT,
          "towns": TOWNS, "errors": [], "carried_over": [], "checks": []}


def check(source, name, status, detail):
    result["checks"].append({"source": source, "check": name, "status": status, "detail": detail})


def get_json(url, tries=4, timeout=90):
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return json.load(r)
        except Exception as e:
            last = e; time.sleep(3 * (i + 1))
    raise last


def maybe_fail(name):
    if name in FORCE_FAIL:
        raise RuntimeError("forced failure for testing")


# ------------------------------------------------------------------ ECMWF ENS
def run_age_check(run):
    """The 00 UTC run is published about 8 h later and replaced about 20 h after its start."""
    age = (dt.datetime.now(UTC) - run).total_seconds() / 3600
    check("ecmwf", "Antigüedad de la corrida", "ok" if age <= 22 else "warn",
          f"{age:.0f} h desde el inicio de la corrida" + ("" if age <= 22 else "; puede haber una más reciente sin publicar"))


def reuse_ecmwf(latest):
    """The site is rebuilt every hour, but ECMWF publishes a new run only twice a day.
    If the latest run is the one already published and it was complete, reuse it
    instead of downloading the same fields again."""
    old = (prev or {}).get("ecmwf")
    run = latest.replace(tzinfo=UTC)
    if not old or old.get("run_utc") != run.isoformat(timespec="minutes"):
        return None
    if old.get("fields_received") != old.get("fields_expected"):
        return None
    keep = {"Campos recibidos", "Valores dentro de 0–100 %", "Celdas del mapa completas",
            "Puntos de la cuenca alta promediados"}
    for c in (prev or {}).get("checks", []):
        if c.get("source") == "ecmwf" and c.get("check") in keep:
            check("ecmwf", c["check"], c["status"], c["detail"])
    check("ecmwf", "Servidor usado", "ok", "sin corrida nueva: se reutilizan los datos ya descargados de esta corrida")
    run_age_check(run)
    return old


def ecmwf():
    maybe_fail("ecmwf")
    from ecmwf.opendata import Client
    import eccodes
    target = os.path.join(WORK, "ep.grib2")
    used, run, last, steps = None, None, None, None
    for src in ("ecmwf", "aws", "azure", "google"):
        try:
            cl = Client(source=src)
            latest = cl.latest(type="ep", stream="enfo", param="tpg20", step="0-24")
            reused = reuse_ecmwf(latest)
            if reused:
                return reused
            steps = STEPS_00UTC if latest.hour == 0 else STEPS_12UTC
            r = cl.retrieve(type="ep", stream="enfo", param=ECMWF_PARAMS, step=steps,
                            date=latest.strftime("%Y%m%d"), time=latest.hour, target=target)
            used, run = src, r.datetime.replace(tzinfo=UTC); break
        except Exception as e:
            last = e
    if not used:
        raise last
    fields, lats, lons = {}, None, None
    with open(target, "rb") as f:
        while True:
            h = eccodes.codes_grib_new_from_file(f)
            if h is None:
                break
            sn = eccodes.codes_get(h, "shortName"); st = eccodes.codes_get(h, "stepRange")
            ni = eccodes.codes_get(h, "Ni"); nj = eccodes.codes_get(h, "Nj")
            if lats is None:
                la1 = eccodes.codes_get(h, "latitudeOfFirstGridPointInDegrees")
                lo1 = eccodes.codes_get(h, "longitudeOfFirstGridPointInDegrees")
                dx = eccodes.codes_get(h, "iDirectionIncrementInDegrees")
                dy = eccodes.codes_get(h, "jDirectionIncrementInDegrees")
                lats = la1 - dy * np.arange(nj)
                lons = lo1 + dx * np.arange(ni); lons = np.where(lons > 180, lons - 360, lons)
            fields[(sn, st)] = eccodes.codes_get_values(h).reshape(nj, ni)
            eccodes.codes_release(h)
    order = np.argsort(lons); lons_s = lons[order]
    sub = lambda v: v[:, order]

    def bilinear(v, la, lo):
        vv = sub(v)
        i = np.searchsorted(-lats, -la) - 1; j = np.searchsorted(lons_s, lo) - 1
        ty = (la - lats[i]) / (lats[i + 1] - lats[i]); tx = (lo - lons_s[j]) / (lons_s[j + 1] - lons_s[j])
        return float(vv[i, j] * (1 - tx) * (1 - ty) + vv[i, j + 1] * tx * (1 - ty)
                     + vv[i + 1, j] * (1 - tx) * ty + vv[i + 1, j + 1] * tx * ty)

    mi_b = (lats >= BASIN["lat0"]) & (lats <= BASIN["lat1"])
    mj_b = (lons_s >= BASIN["lon0"]) & (lons_s <= BASIN["lon1"])
    n_basin = int(mi_b.sum() * mj_b.sum())
    expected = len(ECMWF_PARAMS) * len(steps)
    got = sum(1 for p in ECMWF_PARAMS for s in steps if (p, s) in fields)
    out_of_range = 0
    days = []
    for st in steps:
        a, b = [int(x) for x in st.split("-")]
        row = {"step": st,
               "start_lima": (run + dt.timedelta(hours=a)).astimezone(LIMA).isoformat(timespec="minutes"),
               "end_lima": (run + dt.timedelta(hours=b)).astimezone(LIMA).isoformat(timespec="minutes"),
               "city": {}, "basin": {}, "basin_max": {}}
        for p in ECMWF_PARAMS:
            if (p, st) not in fields:
                row["city"][p] = row["basin"][p] = row["basin_max"][p] = None; continue
            v = fields[(p, st)]
            out_of_range += int(((v < -0.5) | (v > 100.5)).sum())
            row["city"][p] = round(min(100, max(0, bilinear(v, *CITY))))
            box = sub(v)[np.ix_(mi_b, mj_b)]
            row["basin"][p] = round(float(np.clip(box, 0, 100).mean()))
            row["basin_max"][p] = round(float(np.clip(box, 0, 100).max()))
        days.append(row)
    mi = (lats >= EXT["lat0"] - .01) & (lats <= EXT["lat1"] + .01)
    mj = (lons_s >= EXT["lon0"] - .01) & (lons_s <= EXT["lon1"] + .01)
    g20 = sub(fields[("tpg20", steps[0])])[np.ix_(mi, mj)]; g10 = sub(fields[("tpg10", steps[0])])[np.ix_(mi, mj)]
    n_cells = int(g20.size); n_nan = int(np.isnan(g20).sum())
    grid = {"lats": [round(float(x), 3) for x in lats[mi]], "lons": [round(float(x), 3) for x in lons_s[mj]],
            "p20": np.rint(np.clip(np.nan_to_num(g20, nan=-1), -1, 100)).astype(int).tolist(),
            "p10": np.rint(np.clip(np.nan_to_num(g10, nan=-1), -1, 100)).astype(int).tolist(),
            "step": steps[0], "dx": 0.25}
    check("ecmwf", "Campos recibidos", "ok" if got == expected else "fail",
          f"{got} de {expected} (4 umbrales × 5 periodos de 24 h)")
    check("ecmwf", "Valores dentro de 0–100 %", "ok" if out_of_range == 0 else "warn",
          f"{out_of_range} valores fuera de rango" if out_of_range else "todos en rango")
    check("ecmwf", "Celdas del mapa completas", "ok" if n_nan == 0 else "warn",
          f"{n_cells - n_nan} de {n_cells} celdas con dato")
    check("ecmwf", "Puntos de la cuenca alta promediados", "ok" if n_basin >= 9 else "warn",
          f"{n_basin} puntos de malla de 0,25°")
    check("ecmwf", "Servidor usado", "ok", "ECMWF" if used == "ecmwf" else f"espejo en la nube ({used})")
    run_age_check(run)
    return {"run_utc": run.isoformat(timespec="minutes"), "days": days, "grid": grid,
            "basin_box": BASIN, "basin_points": n_basin, "city": CITY, "server": used,
            "fields_expected": expected, "fields_received": got}


# ------------------------------------------------------------------ GloFAS
def return_levels(clim):
    vals = np.sort(np.array(clim["annual_max"], dtype=float)); n = len(vals)
    ranks = np.arange(1, n + 1); T = (n + 0.12) / (ranks - 0.44); desc = vals[::-1]
    lv = lambda t: float(np.interp(math.log(t), np.log(T[::-1]), desc[::-1]))
    return {"2": round(lv(2)), "5": round(lv(5)), "20": round(lv(20))}


def glofas():
    maybe_fail("river")
    la, lo = RIVER_CELL
    d = get_json("https://flood-api.open-meteo.com/v1/flood?latitude=%s&longitude=%s"
                 "&daily=river_discharge,river_discharge_median,river_discharge_p25,"
                 "river_discharge_p75,river_discharge_min,river_discharge_max"
                 "&past_days=45&forecast_days=30" % (la, lo))
    dd = d["daily"]; today = NOW.astimezone(LIMA).date().isoformat()
    rows = [{"d": t, "q": dd["river_discharge"][i], "med": dd["river_discharge_median"][i],
             "p25": dd["river_discharge_p25"][i], "p75": dd["river_discharge_p75"][i],
             "min": dd["river_discharge_min"][i], "max": dd["river_discharge_max"][i], "fc": t >= today}
            for i, t in enumerate(dd["time"])]
    fc = [r for r in rows if r["fc"]]; past = [r for r in rows if not r["fc"]][-30:]
    fc_ok = sum(1 for r in fc if None not in (r["med"], r["p25"], r["p75"], r["min"], r["max"]))
    past_ok = sum(1 for r in past if r["q"] is not None)
    clim_path = os.path.join(HERE, "glofas_climatology.json")
    clim = json.load(open(clim_path))
    rl = return_levels(clim)
    check("river", "Días de pronóstico con estadísticas", "ok" if fc_ok >= 28 else ("warn" if fc_ok >= 10 else "fail"),
          f"{fc_ok} de 30 días")
    check("river", "Días pasados con dato (últimos 30)", "ok" if past_ok >= 28 else "warn", f"{past_ok} de 30 días")
    check("river", "Climatología del modelo", "ok" if clim["n_years"] >= 25 else "warn",
          f"{clim['n_years']} años ({clim['period']}); umbral de 20 años muy incierto")
    # Model-equivalent of the measured 1900 m3/s threshold, from the two validation floods.
    # Lower edge: same-day ratio (model on the measured peak day / highest measured value).
    # Upper edge: peak-to-peak ratio (model annual peak / lowest measured value).
    thr = 1900
    val = [(1467, 3100, 3468, 2569), (795, 1664, 1664, 1204)]   # model same day, measured low, measured high, model peak
    r_lo = min(m_day / m_hi for m_day, m_lo, m_hi, m_pk in val)
    r_hi = max(m_pk / m_lo for m_day, m_lo, m_hi, m_pk in val)
    band = {"low": int(math.floor(thr * r_lo / 100.0) * 100), "high": int(math.ceil(thr * r_hi / 100.0) * 100),
            "ratio_low": round(r_lo, 2), "ratio_high": round(r_hi, 2)}
    return {"cell": [d["latitude"], d["longitude"]], "rows": rows, "today": today,
            "return_levels": rl, "clim_period": clim["period"], "clim_years": clim["n_years"],
            "measured_threshold": thr, "equiv_band": band,
            "validation": [
                {"event": "2017", "measured": "3100–3468", "measured_date": "27 mar. 2017",
                 "model_same_day": 1467, "model_peak": 2569, "model_peak_date": "10 mar. 2017"},
                {"event": "2023", "measured": "1664", "measured_date": "16 mar. 2023 (06:00)",
                 "model_same_day": 795, "model_peak": 1204, "model_peak_date": "30 mar. 2023"}]}


# ------------------------------------------------------------------ GOES-19
def goes():
    maybe_fail("goes")
    import netCDF4
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    key = None
    for back in range(0, 4):
        t = NOW - dt.timedelta(hours=back)
        prefix = "ABI-L2-CMIPF/%d/%03d/%02d/OR_ABI-L2-CMIPF-M6C13_G19" % (t.year, t.timetuple().tm_yday, t.hour)
        xml = urllib.request.urlopen("https://noaa-goes19.s3.amazonaws.com/?list-type=2&prefix=" + prefix,
                                     timeout=60).read().decode()
        keys = re.findall(r"<Key>([^<]+)</Key>", xml)
        if keys:
            key = sorted(keys)[-1]; break
    if not key:
        raise RuntimeError("no GOES-19 band-13 file in the last 4 hours")
    path = os.path.join(WORK, "goes.nc")
    urllib.request.urlretrieve("https://noaa-goes19.s3.amazonaws.com/" + key, path)
    ds = netCDF4.Dataset(path)
    pj = ds.variables["goes_imager_projection"]
    req, rpol = pj.semi_major_axis, pj.semi_minor_axis
    H = pj.perspective_point_height + req; lam0 = math.radians(pj.longitude_of_projection_origin)
    x = ds.variables["x"][:].astype("f8"); y = ds.variables["y"][:].astype("f8")

    def fwd(lat, lon):
        phi, lam = math.radians(lat), math.radians(lon)
        e2 = (req**2 - rpol**2) / req**2
        phic = math.atan((rpol**2 / req**2) * math.tan(phi))
        rc = rpol / math.sqrt(1 - e2 * math.cos(phic)**2)
        sx = H - rc * math.cos(phic) * math.cos(lam - lam0)
        sy = -rc * math.cos(phic) * math.sin(lam - lam0); sz = rc * math.sin(phic)
        return math.asin(-sy / math.sqrt(sx**2 + sy**2 + sz**2)), math.atan(sz / sx)

    xs, ys = zip(*[fwd(la, lo) for la in (EXT["lat0"] - .3, EXT["lat1"] + .3) for lo in (EXT["lon0"] - .3, EXT["lon1"] + .3)])
    ix = np.where((x >= min(xs)) & (x <= max(xs)))[0]; iy = np.where((y >= min(ys)) & (y <= max(ys)))[0]
    xi = x[ix[0]:ix[-1] + 1]; yi = y[iy[0]:iy[-1] + 1]
    cmi = ds.variables["CMI"][iy[0]:iy[-1] + 1, ix[0]:ix[-1] + 1].astype("f8").filled(np.nan)
    X, Y = np.meshgrid(xi, yi)
    a = np.sin(X)**2 + np.cos(X)**2 * (np.cos(Y)**2 + (req**2 / rpol**2) * np.sin(Y)**2)
    b = -2 * H * np.cos(X) * np.cos(Y); c = H**2 - req**2
    rs = (-b - np.sqrt(b**2 - 4 * a * c)) / (2 * a)
    sx = rs * np.cos(X) * np.cos(Y); sy = -rs * np.sin(X); sz = rs * np.cos(X) * np.sin(Y)
    lat = np.degrees(np.arctan((req**2 / rpol**2) * sz / np.sqrt((H - sx)**2 + sy**2)))
    lon = np.degrees(lam0 - np.arctan(sy / (H - sx)))
    tC = cmi - 273.15
    tstart = dt.datetime.strptime(ds.time_coverage_start[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=UTC)
    in_ext = (lat >= EXT["lat0"]) & (lat <= EXT["lat1"]) & (lon >= EXT["lon0"]) & (lon <= EXT["lon1"])
    valid_pct = round(100 * float(np.isfinite(tC[in_ext]).sum()) / max(1, int(in_ext.sum())), 1)
    near = ((lat - CITY[0])**2 + ((lon - CITY[1]) * math.cos(math.radians(5)))**2) < (50 / 111.0)**2
    basin = (lat >= BASIN["lat0"]) & (lat <= BASIN["lat1"]) & (lon >= BASIN["lon0"]) & (lon <= BASIN["lon1"])

    def share(m):
        m = m & np.isfinite(tC)
        return None if m.sum() == 0 else round(100 * float((tC[m] < -50).sum()) / float(m.sum()), 1)
    cols = [(0.00, (0.55, 0.62, 0.70, 0.00)), (0.30, (0.62, 0.70, 0.80, 0.35)), (0.45, (0.95, 0.85, 0.30, 0.85)),
            (0.62, (0.96, 0.55, 0.15, 0.92)), (0.80, (0.85, 0.15, 0.20, 0.95)), (1.00, (0.55, 0.10, 0.60, 1.00))]
    cm = LinearSegmentedColormap.from_list("tops", cols)
    W = 540; Hh = int(W * (EXT["lat1"] - EXT["lat0"]) / (EXT["lon1"] - EXT["lon0"]))
    fig = plt.figure(figsize=(W / 100, Hh / 100), dpi=100); ax = fig.add_axes([0, 0, 1, 1]); ax.set_axis_off()
    ax.pcolormesh(lon, lat, np.clip(-tC / 80.0, 0, 1), cmap=cm, vmin=0, vmax=1, shading="auto")
    ax.set_xlim(EXT["lon0"], EXT["lon1"]); ax.set_ylim(EXT["lat0"], EXT["lat1"])
    buf = io.BytesIO(); fig.savefig(buf, format="png", transparent=True); plt.close(fig); ds.close()
    check("goes", "Píxeles válidos en el área del mapa", "ok" if valid_pct >= 95 else "warn", f"{valid_pct:.1f} %".replace(".", ","))
    return {"scan_utc": tstart.isoformat(timespec="minutes"), "file": key.split("/")[-1],
            "png": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(),
            "cold_share_city_50km": share(near), "cold_share_basin": share(basin),
            "min_top_city_C": round(float(np.nanmin(np.where(near, tC, np.nan))), 1), "valid_pct": valid_pct}


# ------------------------------------------------------------------ UDEP radar
def udep():
    maybe_fail("udep")
    page = "https://ecrmm.udep.edu.pe/Radar/lluvia.html"
    base = "https://ecrmm.udep.edu.pe/Radar/src/"
    out = {"mode": UDEP_MODE, "page": page, "live_img": base + "live/radar.png", "live_anim": base + "lluvia_3h/3h.gif"}
    if UDEP_MODE == "link":
        check("udep", "Modo", "ok", "solo enlace (no se reproducen imágenes de la UDEP)")
        return out
    req = urllib.request.Request(base + "live/radar.png?t=%d" % time.time(), headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            lm = r.headers.get("Last-Modified"); raw = r.read()
    except Exception as e:
        if UDEP_MODE != "live":
            raise
        # live mode: visitors' browsers load UDEP's image directly, so a failed check here is only a warning
        out["time_utc"] = None
        check("udep", "Servidor de la UDEP respondió", "warn", "no respondió a la comprobación: " + repr(e)[:80])
        return out
    import email.utils
    t = email.utils.parsedate_to_datetime(lm).astimezone(UTC) if lm else None
    out["time_utc"] = t.isoformat(timespec="minutes") if t else None
    if UDEP_MODE == "live":
        check("udep", "Servidor de la UDEP respondió", "ok", f"imagen de {len(raw)//1024} KB")
        return out
    from PIL import Image                               # snapshot (private preview only)
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    im.resize((1500, int(im.height * 1500 / im.width)), Image.LANCZOS).save(os.path.join(OUT, "radar.jpg"), quality=82, optimize=True)
    out["img"] = "radar.jpg"; out["anim"] = None
    try:
        gif = Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(base + "lluvia_3h/3h.gif?t=%d" % time.time(), headers=UA), timeout=90).read()))
        n = getattr(gif, "n_frames", 1); idx = list(range(0, n, 4)) + ([n - 1] if (n - 1) % 4 else [])
        frames = []
        for i in idx:
            gif.seek(i); fr = gif.convert("RGB"); frames.append(fr.resize((1000, int(fr.height * 1000 / fr.width)), Image.LANCZOS))
        frames[0].save(os.path.join(OUT, "radar_3h.webp"), save_all=True, append_images=frames[1:],
                       duration=[350] * (len(frames) - 1) + [1600], loop=0, quality=60, method=4)
        out["anim"] = "radar_3h.webp"; out["frames"] = len(frames); out["frames_source"] = n
    except Exception as e:
        result["errors"].append("udep_anim: %s" % repr(e)[:200])
    check("udep", "Imagen y animación copiadas", "ok" if out.get("anim") else "warn",
          f"animación de {out.get('frames', 0)} cuadros (de {out.get('frames_source', '?')})")
    return out


# ------------------------------------------------------------------ coastline
# ------------------------------------------------------------------ Piura airport (METAR)
def metar():
    """Hourly METAR from Piura airport. The PPxxx remark is the rain in the hour ending at the report
    (tenths of mm; PPTRZ = trace). The service keeps about 15 days, so each run rebuilds the daily
    totals of the last 7 days from scratch; days missing from the service are carried over from the
    previous data.json."""
    maybe_fail("metar")
    data = get_json("https://aviationweather.gov/api/data/metar?ids=SPUR&format=json&hours=360", tries=3, timeout=90)
    seen, obs = set(), []
    for m in data:
        if m.get("metarType", "METAR") != "METAR" or m["reportTime"] in seen:
            continue                                          # routine reports only, no duplicates
        seen.add(m["reportTime"])
        pp = re.search(r"\bPP(\d{3}|TRZ)\b", m.get("rawOb", ""))
        mm = None if not pp else (0.05 if pp.group(1) == "TRZ" else int(pp.group(1)) / 10.0)
        t = dt.datetime.fromisoformat(m["reportTime"].replace("Z", "+00:00")).astimezone(UTC)
        obs.append({"t": t, "wx": m.get("wxString") or "", "mm": mm})
    obs.sort(key=lambda o: o["t"], reverse=True)
    if not obs:
        raise RuntimeError("no METAR reports")
    # daily totals, calendar day in Lima time; each value belongs to the hour that ends at the report
    today = NOW.astimezone(LIMA).date()
    want = [today - dt.timedelta(days=k) for k in range(7, -1, -1)]
    want_arch = [today - dt.timedelta(days=k) for k in range(ARCHIVE_DAYS, 0, -1)]   # complete days only
    acc = {d: {"mm": 0.0, "n": 0, "wet": False} for d in set(want) | set(want_arch)}
    for o in obs:
        d = (o["t"].astimezone(LIMA) - dt.timedelta(minutes=30)).date()
        if d in acc and o["mm"] is not None:
            acc[d]["mm"] += o["mm"] if o["mm"] >= 0.1 else 0.0; acc[d]["n"] += 1      # a trace counts as 0 in totals
            acc[d]["wet"] |= o["mm"] >= 0.1 or bool(re.search(r"RA|DZ|TS", o["wx"]))
    old = {x["d"]: x for x in ((prev or {}).get("metar") or {}).get("days", [])}
    days = []
    for d in want:
        a = acc[d]; iso = d.isoformat()
        if a["n"] == 0 and iso in old:
            days.append(old[iso]); continue                   # not served any more: keep what we had
        days.append({"d": iso, "mm": round(a["mm"], 1), "n": a["n"], "wet": a["wet"]})
    # longer archive of complete days for the forecast check in the advanced page; the service
    # keeps about 15 days, so older days come from the previous data.json
    old_arch = {x["d"]: x for x in ((prev or {}).get("metar") or {}).get("archivo", [])}
    old_arch.update({k: v for k, v in old.items() if k not in old_arch})
    archivo = []
    for d in want_arch:
        a = acc[d]; iso = d.isoformat()
        new = {"d": iso, "mm": round(a["mm"], 1), "n": a["n"], "wet": a["wet"]}
        keep = old_arch.get(iso)
        if keep and keep.get("n", 0) > a["n"]:
            new = keep                                        # the service now holds fewer hours of that day
        if new["n"] > 0:
            archivo.append(new)
    last = obs[0]["t"]
    age = (NOW - last).total_seconds() / 3600
    recent = [o for o in obs if (NOW - o["t"]).total_seconds() <= 30 * 3600]
    with_pp = sum(1 for o in recent if o["mm"] is not None)
    gaps = [x["d"][5:] for x in days[:-1] if x["n"] < 20]
    check("metar", "Último reporte", "ok" if age <= 2 else "warn", f"{age:.1f} h de antigüedad")
    check("metar", "Reportes con lluvia horaria", "ok" if with_pp >= 0.8 * len(recent) else "warn", f"{with_pp} de {len(recent)} en 30 h")
    check("metar", "Lluvia por día (7 días)", "ok" if not gaps else "warn",
          "días completos" if not gaps else "menos de 20 horas con dato: " + ", ".join(gaps))
    full = sum(1 for x in archivo if x["n"] >= 20)
    check("metar", "Archivo de días completos", "ok" if full >= 7 else "warn", f"{full} días con 20 horas o más de dato")
    return {"station": "SPUR", "days": days, "archivo": archivo,
            "obs": [{"t": o["t"].isoformat(timespec="minutes"), "wx": o["wx"], "mm": o["mm"]} for o in recent]}


# ------------------------------------------------------------ GORE Piura daily report (advanced mode)
GORE = "https://servicios.regionpiura.gob.pe/datosh/"
_GORE_CTX = None


def _aia_context(host):
    """TLS context that completes a server chain missing its intermediate certificate, as browsers do:
    read the server's certificate, download the issuer named in its Authority Information Access field,
    and add it for path building. Verification against the system roots stays on."""
    import ssl
    from cryptography import x509
    from cryptography.x509.oid import ExtensionOID, AuthorityInformationAccessOID
    from cryptography.hazmat.primitives.serialization import Encoding
    leaf = x509.load_pem_x509_certificate(ssl.get_server_certificate((host, 443)).encode())
    aia = leaf.extensions.get_extension_for_oid(ExtensionOID.AUTHORITY_INFORMATION_ACCESS).value
    urls = [d.access_location.value for d in aia if d.access_method == AuthorityInformationAccessOID.CA_ISSUERS]
    if not urls:
        raise RuntimeError("certificate without issuer URL")
    raw = urllib.request.urlopen(urllib.request.Request(urls[0], headers=UA), timeout=30).read()
    try:
        inter = x509.load_der_x509_certificate(raw)
    except ValueError:
        inter = x509.load_pem_x509_certificate(raw)
    ctx = ssl.create_default_context()
    ctx.load_verify_locations(cadata=inter.public_bytes(Encoding.PEM).decode())
    return ctx


def _gore_get(path, timeout=60):
    global _GORE_CTX
    req = urllib.request.Request(GORE + path, headers=UA)
    try:
        return urllib.request.urlopen(req, timeout=timeout, context=_GORE_CTX).read()
    except urllib.error.URLError as e:
        if _GORE_CTX is not None or "CERTIFICATE_VERIFY_FAILED" not in repr(e):
            raise
        _GORE_CTX = _aia_context("servicios.regionpiura.gob.pe")
        return urllib.request.urlopen(req, timeout=timeout, context=_GORE_CTX).read()


GORE_START = dt.date(2026, 11, 1)                 # start of the 2026 El Niño Costero rains; archive kept from here


def gore():
    """Daily hydrometeorological report of the Chira-Piura system published by the Gobierno Regional de Piura
    (rivers, Poechos, Sullana and Los Ejidos dams, canals), as CSV. Permission to reuse obtained by the site
    owner (18 Dec 2026). Every report since GORE_START is kept in an archive; each run downloads only the
    days it does not have, plus the last two (they are sometimes revised)."""
    maybe_fail("gore")
    import csv
    today = NOW.astimezone(LIMA).date()
    months, d = [], GORE_START.replace(day=1)
    while d <= today:
        months.append((d.year, d.month)); d = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    keys = []
    for y, m in months:
        try:
            lst = json.loads(_gore_get("data/%d/%d" % (y, m)).decode("utf-8"))
            keys += [x["fkey"] for x in lst if x.get("fkey") and x["fkey"] >= GORE_START.isoformat()]
        except Exception:
            if (y, m) == months[-1]:
                raise
    keys = sorted(set(keys))
    if not keys:
        raise RuntimeError("sin informes publicados")
    old = ((prev or {}).get("gore") or {}).get("archivo") or {}
    puntos, dias = dict(old.get("puntos") or {}), dict(old.get("dias") or {})
    num = lambda v: float(v) if v not in (None, "") else None
    want = [k for k in keys if k not in dias] + [k for k in keys[-2:] if k in dias]
    rows_last, got = None, 0
    for k in want + ([keys[-1]] if keys[-1] not in want else []):
        raw = _gore_get("csv/" + k).decode("utf-8-sig", "replace"); got += 1
        rows, day = [], {}
        for r in csv.DictReader(io.StringIO(raw)):
            row = {"cuenca": (r.get("CUENCA") or "").strip(), "punto": (r.get("ESTACION") or "").strip(),
                   "unidad": (r.get("UNIDAD_MEDIDA") or "").strip(), "tipo": (r.get("TIPO_ESTACION") or "").strip(),
                   "q07": num(r.get("CAUDAL07H")), "prom": num(r.get("PROMEDIO24H")), "max": num(r.get("MAXIMO24H")),
                   "pp": num(r.get("PRECIP24H"))}
            rows.append(row)
            key = row["cuenca"] + "|" + row["punto"]
            puntos[key] = {"cuenca": row["cuenca"], "punto": row["punto"], "unidad": row["unidad"], "tipo": row["tipo"]}
            day[key] = [row["q07"], row["prom"], row["max"], row["pp"]]
        dias[k] = day
        if k == keys[-1]:
            rows_last = rows
    last = keys[-1]
    serie = {}
    for k in keys[-7:]:
        for key, v in dias.get(k, {}).items():
            x = v[1] if v[1] is not None else v[0]
            if x is not None:
                serie.setdefault(key, []).append([k, x])
    age = (today - dt.date.fromisoformat(last)).days
    with_data = sum(1 for r in rows_last if any(r[x] is not None for x in ("q07", "prom", "max")))
    check("gore", "Último informe diario", "ok" if age <= 1 else "warn", f"del {last}; {with_data} de {len(rows_last)} puntos con dato")
    check("gore", "Archivo de informes", "ok", f"{len(dias)} días desde el {min(dias)}; {got} descargados en esta actualización")
    return {"fecha": last, "filas": rows_last, "serie": serie, "csv": GORE + "csv/" + last, "pdf": GORE + "pdf/" + last,
            "archivo": {"puntos": puntos, "dias": {k: dias[k] for k in sorted(dias)}}}


# ------------------------------------------------------------ dengue, CDC-MINSA weekly room (advanced mode)
def epi_week(d):
    """Peruvian epidemiological week (Sunday to Saturday; week 1 holds 4 January)."""
    def start(y):
        j4 = dt.date(y, 1, 4)
        return j4 - dt.timedelta(days=(j4.weekday() + 1) % 7)
    y = d.year
    s = start(y)
    if d < s:
        y -= 1; s = start(y)
    elif d >= start(y + 1):
        y += 1; s = start(y)
    return y, (d - s).days // 7 + 1


DENGUE_MAX_S = 180        # the bulletin is large and its server can be very slow: never hold back the river and rain data for it


def dengue():
    """National summary of the weekly dengue room of CDC-MINSA (PDF, published about a week after the week
    closes). Permission to reuse obtained by the site owner (18 Dec 2026). The 15 MB file is downloaded only
    when a newer week appears; the department tables in it are images, so only the text figures are taken."""
    maybe_fail("dengue")
    y, w = epi_week(NOW.astimezone(LIMA).date())
    old = (prev or {}).get("dengue") or {}
    found = None
    for k in range(0, 6):
        n = w - k
        if n < 1:
            break
        url = "https://www.dge.gob.pe/portal/docs/vigilancia/sala/%d/SE%02d/dengue.pdf" % (y, n)
        req = urllib.request.Request(url, method="HEAD", headers=UA)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                if r.geturl() == url and "pdf" in (r.headers.get("Content-Type") or ""):
                    found = (n, url, r.headers.get("Last-Modified")); break
        except Exception:
            continue
    if not found:
        raise RuntimeError("no se encontró el boletín semanal")
    n, url, lm = found
    if old.get("url") == url and old.get("last_modified") == lm and old.get("por_anio"):
        check("dengue", "Boletín semanal", "ok", f"SE {n}, sin cambios desde la última lectura")
        return old

    def keep_old(reason):
        """Show the previous bulletin and leave the new one alone for a day, instead of downloading it again every hour."""
        print("dengue:", reason)
        if not old.get("casos"):
            raise RuntimeError(reason)
        result["carried_over"].append("dengue")
        check("dengue", "Boletín semanal", "warn", f"{reason} (SE {n}); se muestra la SE {old['se']}")
        return dict(old, no_leido={"url": url, "last_modified": lm, "motivo": reason,
                                   "reintentar_utc": (NOW + dt.timedelta(hours=24)).isoformat(timespec="minutes")})

    skip = old.get("no_leido") or {}
    if skip.get("url") == url and skip.get("last_modified") == lm and NOW < dt.datetime.fromisoformat(skip["reintentar_utc"]):
        result["carried_over"].append("dengue")
        check("dengue", "Boletín semanal", "warn", f"{skip['motivo']} (SE {n}); se muestra la SE {old['se']}")
        return old
    from pypdf import PdfReader
    path = os.path.join(WORK, "dengue.pdf")
    req = urllib.request.Request(url, headers=UA)
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=60) as r, open(path, "wb") as f:
            while True:
                b = r.read1(1 << 16)
                if not b:
                    break
                f.write(b)
                if time.monotonic() - t0 > DENGUE_MAX_S:
                    raise TimeoutError
    except OSError:                                          # includes timeouts and dropped connections
        return keep_old("el boletín nuevo no terminó de descargarse")
    rd = PdfReader(path)
    t1 = re.sub(r"\s+", " ", rd.pages[0].extract_text() or "")
    m = re.search(r"Hasta la SE (\d+) del (\d{4}), se han notificado (\d+) casos.*?se report[óo] (\d+) defunciones \((\d+) relacionadas a dengue y (\d+) en investigaci[óo]n\)", t1)
    if not m:
        print("dengue, texto de la página 1:", t1[:1500])
        return keep_old("no se reconoció el resumen nacional del boletín nuevo")
    out = {"url": url, "last_modified": lm, "se": int(m.group(1)), "anio": int(m.group(2)), "casos": int(m.group(3)),
           "fallecidos": int(m.group(4)), "relacionados": int(m.group(5)), "investigacion": int(m.group(6))}
    m2 = re.search(r"En el (\d{4}) en la misma semana se ha notificado (\d+) casos y la incidencia de ([\d,]+) por 100 mil hab\. Se notific[óo] (\d+) defunciones", t1)
    if m2:
        out["anterior"] = {"anio": int(m2.group(1)), "casos": int(m2.group(2)), "incidencia": float(m2.group(3).replace(",", ".")), "fallecidos": int(m2.group(4))}
    t3 = re.sub(r"\s+", " ", rd.pages[2].extract_text() or "") if len(rd.pages) > 2 else ""
    yrs = re.search(r"((?:20\d\d\s+){14}20\d\d)\*", t3)
    serie = {}
    for key, lab in (("grave", "Dengue grave"), ("con_signos", "Dengue c/signos"), ("sin_signos", "Dengue s/signos"), ("incidencia", "Incidencia X100 mil hab."), ("fallecidos_anio", "Fallecidos")):
        mm = re.search(re.escape(lab) + r" ((?:[\d,]+ ){14}[\d,]+)", t3)
        if mm:
            vals = [float(v.replace(",", ".")) if "," in v else int(v) for v in mm.group(1).split()]
            serie[key] = vals
            if key != "fallecidos_anio":
                out[key] = vals[-1]
    if yrs and all(k in serie for k in ("grave", "con_signos", "sin_signos")):
        years = [int(y) for y in yrs.group(1).split()]
        out["por_anio"] = [{"anio": y, "casos": serie["grave"][i] + serie["con_signos"][i] + serie["sin_signos"][i],
                            "incidencia": serie.get("incidencia", [None] * 15)[i], "fallecidos": serie.get("fallecidos_anio", [None] * 15)[i]}
                           for i, y in enumerate(years)]
    check("dengue", "Boletín semanal", "ok", f"SE {out['se']}: {out['casos']} casos y {out['fallecidos']} defunciones")
    return out


NORTE = {"SPUR": ("Piura", "Aeropuerto Guillermo Concha Iberico"), "SPYL": ("Talara", "Aeropuerto Capitán Víctor Montes Arias"),
         "SPME": ("Tumbes", "Aeropuerto Pedro Canga Rodríguez"), "SPHI": ("Chiclayo", "Aeropuerto José Quiñones Gonzales")}


def metar_norte():
    """Latest conditions at the four airports of the north coast (open METAR, aviationweather.gov):
    temperature, dew point, wind, weather, rain in the last hour and rain so far today (Lima day)."""
    maybe_fail("metar_norte")
    data = get_json("https://aviationweather.gov/api/data/metar?ids=%s&format=json&hours=30" % ",".join(NORTE),
                    tries=3, timeout=90)
    today = NOW.astimezone(LIMA).date()
    out = []
    for code, (city, name) in NORTE.items():
        rows = sorted((m for m in data if m.get("icaoId") == code), key=lambda m: m["reportTime"], reverse=True)
        if not rows:
            out.append({"id": code, "ciudad": city, "nombre": name, "t": None}); continue
        last = rows[0]
        seen, rout = set(), []
        for m in reversed(rows):                              # oldest first, routine reports only
            if m.get("metarType", "METAR") == "METAR" and m["reportTime"] not in seen:
                seen.add(m["reportTime"]); rout.append(m)
        mm_day, n_day, last_pp, closed = 0.0, 0, None, None
        prev_t = None
        for m in rout:
            t = dt.datetime.fromisoformat(m["reportTime"].replace("Z", "+00:00")).astimezone(UTC)
            gap_h = (t - prev_t).total_seconds() / 3600 if prev_t else None
            prev_t = t
            pp = re.search(r"\bPP(\d{3}|TRZ)\b", m.get("rawOb", ""))
            if not pp:
                continue
            v = 0.05 if pp.group(1) == "TRZ" else int(pp.group(1)) / 10.0
            last_pp = {"t": t.isoformat(timespec="minutes"), "mm": v}
            if (t.astimezone(LIMA) - dt.timedelta(minutes=30)).date() == today:
                mm_day += v if v >= 0.1 else 0.0; n_day += 1
                if gap_h and gap_h > 1.6 and v >= 0.1:        # airport closed overnight: rain since the last report
                    closed = {"mm": v, "desde": (t - dt.timedelta(hours=gap_h)).isoformat(timespec="minutes"),
                              "hasta": t.isoformat(timespec="minutes")}
        t = dt.datetime.fromisoformat(last["reportTime"].replace("Z", "+00:00")).astimezone(UTC)
        num = lambda k: last.get(k) if isinstance(last.get(k), (int, float)) else None
        out.append({"id": code, "ciudad": city, "nombre": name, "t": t.isoformat(timespec="minutes"),
                    "temp": num("temp"), "dewp": num("dewp"), "wdir": last.get("wdir"), "wspd": num("wspd"),
                    "wgst": num("wgst"), "wx": last.get("wxString") or "", "raw": last.get("rawOb", ""),
                    "pp_ultima": last_pp, "hoy_mm": round(mm_day, 1), "hoy_n": n_day, "tras_cierre": closed})
    fresh = [o for o in out if o["t"] and (NOW - dt.datetime.fromisoformat(o["t"])).total_seconds() <= 3 * 3600]
    check("metar_norte", "Aeropuertos con reporte reciente", "ok" if len(fresh) == len(NORTE) else "warn",
          f"{len(fresh)} de {len(NORTE)} con reporte de menos de 3 h")
    return {"aeropuertos": out}


# ------------------------------------------------------------------ SENAMHI open services (IDESEP GeoServer)
IDESEP = "https://idesep.senamhi.gob.pe/geoserver"
CITY_BOX = "POLYGON((-80.72 -5.26,-80.56 -5.26,-80.56 -5.12,-80.72 -5.12,-80.72 -5.26))"   # Piura, Castilla, 26 de Octubre


def wfs(ws, layer, **kw):
    q = {"service": "WFS", "version": "1.0.0", "request": "GetFeature", "typeName": f"{ws}:{layer}",
         "outputFormat": "application/json", "srsName": "EPSG:4326"}
    q.update(kw)
    url = f"{IDESEP}/{ws}/ows?" + "&".join(f"{k}={urllib.parse.quote(str(v), safe=':,()-_.')}" for k, v in q.items())
    # after one timeout the other layers get a single short try: a full outage must not hold the update for ten minutes
    slow = wfs.down
    try:
        return get_json(url, tries=1 if slow else 2, timeout=15 if slow else 40)
    except Exception as e:
        wfs.down = wfs.down or "timed out" in repr(e)
        raise


wfs.down = False


def senamhi_open():
    maybe_fail("senamhi_open")
    out, okc = {}, 0
    # 24 h rain warning: level at the city centre (the layer is replaced with each daily issue)
    try:
        j = wfs("g_prono_pp_24h", "view_aviso24h", propertyName="nivel,fecha",
                CQL_FILTER=f"INTERSECTS(geom,POINT({CITY[1]} {CITY[0]}))")
        lv = [int(re.sub(r"\D", "", f["properties"]["nivel"]) or 0) for f in j["features"]]
        fecha = (j["features"][0]["properties"]["fecha"] or "")[:10] if j["features"] else None
        out["aviso24h"] = {"nivel": max(lv) if lv else 1, "fecha": fecha}
        age_d = (NOW.astimezone(LIMA).date() - dt.date.fromisoformat(fecha)).days if fecha else None
        check("senamhi_open", "Aviso de lluvias 24 h", "ok" if (fecha and age_d <= 1) else "warn",
              f"nivel {out['aviso24h']['nivel']} en la ciudad; emitido el {fecha}" if fecha else "la ciudad no está en ninguna zona con aviso")
        okc += 1
    except Exception as e:
        out["aviso24h"] = None; check("senamhi_open", "Aviso de lluvias 24 h", "fail", repr(e)[:120])
    # Active hydrological warnings in the department of Piura (Piura and Chira basins)
    # The service at times returns an empty list while warnings are in force (31 Dec 2026), so an empty list is checked against the backup copy
    empty = False
    try:
        j = wfs("g_dbphisis", "aviso_hidro_pub", CQL_FILTER="nom_departamento='PIURA'")
        keep = ("nom_estacion", "nom_cuenca", "nivel", "color_text", "fecha_hora", "num_aviso", "titulo",
                "peligro_nivel", "recomendacion_nivel", "nom_provincia", "nom_distrito")
        out["hidro"] = [{k: f["properties"].get(k) for k in keep} for f in j["features"]]
        if not out["hidro"]: empty = True; raise ValueError("lista vacía")
        check("senamhi_open", "Avisos hidrológicos (Piura)", "ok", f"{len(out['hidro'])} vigentes")
        okc += 1
    except Exception as e:
        try:                                                # backup: the same warnings as copied by Observatorio Río Piura (CC BY 4.0), if under 3 h old
            o = get_json("https://raw.githubusercontent.com/LuisEduardoValverdeRamos/observatorio-rio-piura/main/data/latest.json", tries=2, timeout=30)
            old = (NOW - dt.datetime.fromisoformat((o.get("hydro_warnings_confirmed_utc") or o["generated_at_utc"]).replace("Z", "+00:00"))).total_seconds() / 3600
            if old > 3 or o.get("hydro_warnings_unconfirmed") or not o["hydro_warnings"]: raise ValueError(f"copia de hace {old:.1f} h, sin confirmar o vacía")
            where = {"PUENTE EGUIGUREN": "PIURA", "PUENTE ÑACARA": "CHULUCANAS"}
            out["hidro"] = [{"nom_estacion": w["station"], "nivel": {"amarillo": 1, "naranja": 2, "rojo": 3}[w["level"]], "color_text": w["level_text"],
                             "fecha_hora": w["issued_utc"], "num_aviso": w["number"], "titulo": re.sub(r"\s+", " ", w["title"]), "peligro_nivel": w["danger"],
                             "recomendacion_nivel": w["recommendation"], "nom_distrito": where.get(w["station"])}
                            for w in o["hydro_warnings"] if "TUMBES" not in w["title"].upper()]
            check("senamhi_open", "Avisos hidrológicos (Piura)", "warn", f"{len(out['hidro'])} vigentes, de la copia del Observatorio Río Piura"); okc += 1
        except Exception as e2:
            if empty: out["hidro"] = []; check("senamhi_open", "Avisos hidrológicos (Piura)", "ok", "0 vigentes; copia: " + repr(e2)[:70]); okc += 1
            else: out["hidro"] = None; check("senamhi_open", "Avisos hidrológicos (Piura)", "fail", (repr(e)[:70] + "; copia: " + repr(e2)[:70]))
    # Very-short-term rain warning (nowcasting): newest run that has data anywhere in Peru,
    # then the strongest level touching the city now, in 1 h and in 2 h. Levels: 1 moderate, 2 heavy, 3 extreme.
    try:
        lima = NOW.astimezone(LIMA).replace(tzinfo=None)
        run = None
        for k in range(1, 13):                                          # up to 2 h back, every 10 min
            t = lima - dt.timedelta(minutes=10 * k); t = t.replace(minute=t.minute // 10 * 10, second=0, microsecond=0)
            st = t.strftime("%Y%m%d-%H%M")
            j = wfs("g_nowcasting", "view_nowcasting", maxFeatures=1, propertyName="nivel",
                    viewparams=f"fichero:nowcasting_{st}_analysis_{st}_web")
            if j["features"]:
                run = t; break
        if run is None:
            raise RuntimeError("no nowcasting run found in the last 2 hours")
        st = run.strftime("%Y%m%d-%H%M"); res = {}
        for key, mins, kind in (("ahora", 0, "analysis"), ("h1", 60, "forecast"), ("h2", 120, "forecast")):
            vt = (run + dt.timedelta(minutes=mins)).strftime("%Y%m%d-%H%M")
            j = wfs("g_nowcasting", "view_nowcasting", propertyName="nivel,ppmin,ppmax",
                    viewparams=f"fichero:nowcasting_{st}_{kind}_{vt}_web",
                    CQL_FILTER=f"nivel>=1 AND INTERSECTS(geom,{CITY_BOX})")
            lv = [int(f["properties"]["nivel"] or 0) for f in j["features"]]
            res[key] = max(lv) if lv else 0
        out["nowcast"] = {"run_lima": run.isoformat(timespec="minutes"), **res}
        age = (lima - run).total_seconds() / 60
        check("senamhi_open", "Aviso de lluvia a muy corto plazo", "ok" if age <= 60 else "warn",
              f"análisis de las {run:%H:%M} (hora de Lima), {age:.0f} min antes de esta actualización")
        okc += 1
    except Exception as e:
        out["nowcast"] = None; check("senamhi_open", "Aviso de lluvia a muy corto plazo", "fail", repr(e)[:120])
    if okc == 0:
        raise RuntimeError("none of the SENAMHI open services answered")
    return out


def coast():
    cache = os.path.join(HERE, "coast.json")
    if os.path.exists(cache):
        return json.load(open(cache))
    from global_land_mask import globe
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    la = np.arange(EXT["lat0"] - .1, EXT["lat1"] + .1, 0.01); lo = np.arange(EXT["lon0"] - .1, EXT["lon1"] + .1, 0.01)
    LO, LA = np.meshgrid(lo, la)
    cs = plt.contour(LO, LA, globe.is_land(LA, LO).astype(float), levels=[0.5])
    lines = [[[round(float(p[0]), 3), round(float(p[1]), 3)] for p in seg[::3]] for seg in cs.allsegs[0] if len(seg) >= 30]
    plt.close("all"); json.dump(lines, open(cache, "w"))
    return lines


# ------------------------------------------------------------------ previous data (carry-over)
prev = None
try:
    if os.environ.get("PREVIOUS_FILE") and os.path.exists(os.environ["PREVIOUS_FILE"]):
        prev = json.load(open(os.environ["PREVIOUS_FILE"]))
    elif os.environ.get("PREVIOUS_URL"):
        prev = get_json(os.environ["PREVIOUS_URL"].rstrip("/") + "/data.json?t=%d" % time.time(), tries=2, timeout=30)
except Exception as e:
    if "404" not in repr(e):                       # no previous site yet (first run) is not an error
        result["errors"].append("previous: %s" % repr(e)[:150])

# ------------------------------------------------------------ El Niño sea surface temperature index, NOAA CPC (advanced mode)
NINO_URL = "https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for"


def elnino():
    """Weekly Niño 1+2 and Niño 3.4 sea surface temperature (OISST.v2.1, anomalies against 1991-2020), published by
    NOAA's Climate Prediction Center on Mondays. Values are kept as tenths of a degree, one per week from "inicio"."""
    maybe_fail("elnino")
    with urllib.request.urlopen(urllib.request.Request(NINO_URL, headers=UA), timeout=60) as r:
        txt = r.read().decode("ascii", "replace")
    rows = []
    for line in txt.splitlines():
        m = re.match(r"\s*(\d{2})([A-Z]{3})(\d{4})\s", line)
        if not m:
            continue
        mon = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split().index(m.group(2)) + 1
        v = re.findall(r"-?\d+\.\d", line[m.end():])                  # SST and anomaly run together when negative: "20.6-0.1"
        if len(v) != 8:
            raise ValueError("fila semanal incompleta: %r" % line[:60])
        rows.append((dt.date(int(m.group(3)), mon, int(m.group(1))), [round(float(x) * 10) for x in v]))
    if len(rows) < 2000 or any((b[0] - a[0]).days != 7 for a, b in zip(rows, rows[1:])):
        raise ValueError("la serie semanal está incompleta")
    if any(not (100 <= v[i] <= 400 and -100 <= v[i + 1] <= 100) for _, v in rows for i in (0, 4)):
        raise ValueError("valores fuera de rango")
    last = rows[-1][0]
    age = (NOW.astimezone(LIMA).date() - last).days
    check("elnino", "Índice semanal", "ok" if age <= 14 else "warn", f"última semana: centrada en el {last:%d/%m/%Y}")
    return {"url": NINO_URL, "inicio": rows[0][0].isoformat(), "ultima": last.isoformat(),
            "sst12": [v[0] for _, v in rows], "a12": [v[1] for _, v in rows],
            "sst34": [v[4] for _, v in rows], "a34": [v[5] for _, v in rows]}


# ------------------------------------------------------------ sea surface temperature map, NOAA OISST v2.1 (advanced mode)
OISST = "https://noaa-cdr-sea-surface-temp-optimum-interpolation-pds.s3.amazonaws.com/"


def sstmap():
    """Mean of the last seven daily OISST v2.1 fields minus the 1991-2020 mean for the date (sst_clim_1991_2020.npz, built
    by sst_climatology.py), so the map uses the same base period as the CPC index. Two grids, as signed bytes in tenths
    of a degree, north to south (-128 = land): tropical Pacific at 0.5 deg and the coast of Peru at 0.25 deg."""
    maybe_fail("sstmap")
    import netCDF4
    files = {}
    today = NOW.date()
    for first in (today.replace(day=1), (today.replace(day=1) - dt.timedelta(days=1)).replace(day=1)):
        with urllib.request.urlopen(OISST + "?list-type=2&prefix=data/v2.1/avhrr/%s/" % first.strftime("%Y%m"), timeout=60) as r:
            for key in re.findall(r"<Key>([^<]+)</Key>", r.read().decode()):
                m = re.search(r"\.(\d{8})(_preliminary)?\.nc$", key)
                if m and (m.group(1) not in files or not m.group(2)):      # the final file replaces the preliminary one
                    files[m.group(1)] = key
    days = sorted(files)[-7:]
    if len(days) < 7:
        raise RuntimeError("menos de 7 días disponibles")
    dates = [dt.datetime.strptime(d, "%Y%m%d").date() for d in days]
    if (dates[-1] - dates[0]).days > 9:
        raise RuntimeError("faltan días recientes")
    age = (NOW.astimezone(LIMA).date() - dates[-1]).days
    keys = [files[d].rsplit("/", 1)[-1] for d in days]
    note = lambda: check("sstmap", "Mapa de temperatura del mar", "ok" if age <= 4 else "warn", f"7 días hasta el {dates[-1]:%d/%m/%Y}")
    old = (prev or {}).get("sstmap") or {}
    if old.get("archivos") == keys:
        note()
        return old
    tot = None
    for d in days:
        with urllib.request.urlopen(OISST + files[d], timeout=120) as r:
            ds = netCDF4.Dataset("oisst", memory=r.read())
        if abs(float(ds["lat"][280]) + 19.875) > 1e-3 or abs(float(ds["lon"][480]) - 120.125) > 1e-3:
            raise ValueError("la grilla de OISST cambió")
        f = ds["sst"][0, 0, 280:440, 480:1160].astype("f8").filled(np.nan); ds.close()
        tot = f if tot is None else tot + f
    c = np.load(os.path.join(HERE, "sst_clim_1991_2020.npz"))["c"].astype("f8")
    c = np.where(c == -9999, np.nan, c / 20)
    mid = dates[3]; m15 = mid.replace(day=15)                              # monthly means interpolated to the middle day
    oth = ((m15 + dt.timedelta(days=31)) if mid >= m15 else (m15 - dt.timedelta(days=31))).replace(day=15)
    w = abs((mid - m15).days) / abs((oth - m15).days)
    a = tot / 7 - (c[mid.month - 1] * (1 - w) + c[oth.month - 1] * w)
    lat = -19.875 + .25 * np.arange(160); lon = 120.125 + .25 * np.arange(680); cw = np.cos(np.radians(lat))[:, None]

    def box(s, n, west, east):
        k = (lat[:, None] > s) & (lat[:, None] < n) & (lon > west) & (lon < east) & np.isfinite(a)
        return round(float((a * cw)[k].sum() / (cw * np.ones(680))[k].sum()), 1)

    def pack(g):
        b = np.where(np.isfinite(g), np.clip(np.round(g * 10), -127, 127), -128).astype("i1")[::-1]
        return base64.b64encode(b.tobytes()).decode()
    q = a.reshape(80, 2, 340, 2); ok = np.isfinite(q).sum(axis=(1, 3))
    half = np.where(ok >= 2, np.nansum(q, axis=(1, 3)) / np.maximum(ok, 1), np.nan)
    valid = float(np.isfinite(a).mean())
    if valid < .8:
        raise ValueError("demasiadas celdas sin dato")
    note()
    return {"desde": dates[0].isoformat(), "hasta": dates[-1].isoformat(), "archivos": keys,
            "a12": box(-10, 0, 270, 280), "a34": box(-5, 5, 190, 240),
            "pacifico": {"w": 340, "h": 80, "lon0": 120, "lat1": 20, "d": .5, "b64": pack(half)},
            "costa": {"w": 80, "h": 100, "lon0": 265, "lat1": 5, "d": .25, "b64": pack(a[:100, 580:660])}}


LABEL = {"ecmwf": "Pronóstico ECMWF", "river": "Caudal GloFAS", "goes": "Satélite GOES-19", "udep": "Radar UDEP", "coast": "Línea de costa",
         "metar": "Lluvia medida en el aeropuerto", "senamhi_open": "Avisos del SENAMHI (servicios abiertos)",
         "metar_norte": "Aeropuertos del norte (modo avanzado)",
         "gore": "Informe diario del GORE Piura (modo avanzado)", "dengue": "Dengue, CDC-MINSA (modo avanzado)",
         "elnino": "Índice de El Niño, NOAA (modo avanzado)",
         "sstmap": "Mapa de temperatura del mar, NOAA (modo avanzado)"}
for name, fn in [("ecmwf", ecmwf), ("river", glofas), ("goes", goes), ("udep", udep), ("coast", coast),
                 ("metar", metar), ("senamhi_open", senamhi_open), ("metar_norte", metar_norte), ("gore", gore), ("elnino", elnino), ("sstmap", sstmap), ("dengue", dengue)]:
    try:
        result[name] = fn(); print("ok", name)
    except Exception as e:
        msg = "%s: %s" % (name, repr(e)[:300]); result["errors"].append(msg); print("FAIL", msg)
        old = (prev or {}).get(name)
        if old and name != "udep":
            result[name] = old; result["carried_over"].append(name)
            check(name, "Fuente no respondió", "warn", "se muestran los datos de la actualización anterior")
        else:
            result[name] = None
            check(name, "Fuente no respondió", "fail", "sin datos en esta actualización")

man = os.path.join(HERE, "senamhi_manual.json")
result["senamhi"] = json.load(open(man)) if os.path.exists(man) else None
check("senamhi", "Bloque oficial", "ok" if result["senamhi"] else "fail",
      "verificado a mano; ver fecha de revisión" if result["senamhi"] else "archivo senamhi_manual.json ausente")

# ------------------------------------------------------------ PECHP's two-hourly flows, as El Tiempo publishes them
def pechp_auto():
    """Readings of Tambogrande, Sánchez Cerro and Chulucanas by the Chira-Piura project, read from the tables of El Tiempo's
    articles (public WordPress feed, one request per run) by the same code as the pages, site/hoy/pechp.js. What it cannot
    read clearly is skipped. The readings of earlier runs are kept; figures copied by hand prevail when the page joins them."""
    import subprocess
    maybe_fail("pechp")
    js = open(os.path.join(HERE, "..", "site", "hoy", "pechp.js"), encoding="utf-8").read()
    posts = get_json(re.search(r'const FEED = "([^"]+)"', js).group(1), tries=2, timeout=40)
    r = subprocess.run(["node", os.path.join(HERE, "pechp.js")], input=json.dumps({"posts": posts, "prev": pechp_prev}), capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-200:])
    r = json.loads(r.stdout)
    last = max((x["t"] for x in r["ok"]), default="ninguna")
    check("pechp", "Lecturas del PECHP publicadas por El Tiempo", "ok", f"{r['nuevas']} leídas en los artículos recientes, {len(r['no'])} descartadas; última: {last}")
    return r["ok"]


if result["senamhi"] and result["senamhi"].get("rio"):
    pechp_prev = (((prev or {}).get("senamhi") or {}).get("rio") or {}).get("pechpAuto") or []
    try:
        result["senamhi"]["rio"]["pechpAuto"] = pechp_auto(); print("ok pechp")
    except Exception as e:
        result["senamhi"]["rio"]["pechpAuto"] = pechp_prev; print("FAIL pechp", repr(e)[:300])
        check("pechp", "Lecturas del PECHP publicadas por El Tiempo", "warn", "El Tiempo no respondió; se conservan las lecturas anteriores")

with open(os.path.join(OUT, "data.json"), "w") as f:
    json.dump(result, f, ensure_ascii=False, separators=(",", ":"))
print("wrote", os.path.join(OUT, "data.json"), os.path.getsize(os.path.join(OUT, "data.json")), "bytes;",
      "errors:", len(result["errors"]), "carried:", result["carried_over"])
# the one file that the phone widget reads from this site; a failure here leaves the site as it is
try:
    import subprocess
    r = subprocess.run(["node", os.path.join(HERE, "widget_file.js"), OUT], capture_output=True, text=True, timeout=90)
    print(r.stdout.strip() or "FAIL widget_file", r.stderr.strip()[-300:])
except Exception as e:
    print("FAIL widget_file", repr(e)[:300])
ok_core = any(result.get(k) for k in ("ecmwf", "river", "goes"))
sys.exit(0 if ok_core else 2)
