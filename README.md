# Lluvia en Piura

A static, public dashboard on rain and river conditions for Piura, Peru, built entirely from open data. It rebuilds itself every hour on GitHub's free infrastructure: **no server, no API keys, no paid services and no Claude usage.**

What the page shows:
- **Rain probabilities** for Piura city and the upper Piura basin: the share of ECMWF's 51 ensemble scenarios giving at least 10, 20 or 50 mm per 24 h, over 5 days.
- **A cloud-top map** from the NOAA GOES-19 satellite.
- **A 30-day river forecast** from Copernicus GloFAS, read against the model's own 2-, 5- and 20-year flood levels.
- **The UDEP radar**: a link to UDEP's live page by default, or its live image once UDEP gives permission.
- **A SENAMHI / ENFEN box**, kept up to date by hand.
- **SENAMHI's open warnings**, read each hour from its open OGC services: the 24 h rain warning, the very-short-term rain warning (nowcasting) and the hydrological warnings for the department.
- **Rain measured at Piura airport** (hourly METAR), with daily totals for the last 7 days. The service keeps about 15 days of reports, so each run rebuilds the totals; a day no longer served is carried over from the previous `data.json`.
- **A data-health panel**, technical notes and disclaimers.

## Plain-language page (test version)

`site/hoy/` is a second page for readers who are not used to technical reports. It is published at `/hoy/`, carries a "versión de prueba" banner, is not linked from the main page and asks search engines not to index it. It shows, in plain Spanish: SENAMHI's 24 h warning level for the city and any river warnings; whether it is raining now at the airport; SENAMHI's nowcast for the next 2 hours, with SENAMHI's own map layers drawn live over OpenStreetMap; the chance of rain by day and part of day; the river flow read by hand; and heavy rain in the upper basin.

The day-by-day forecast is fetched from Open-Meteo's ensemble API by each visitor's browser (122 members from ECMWF, NOAA GFS and DWD ICON), so it is current when the page is opened and costs nothing. Everything else comes from `data.json`, which the hourly job writes.

## Advanced mode (experimental)

`site/avanzado/` is published at `/avanzado/`, linked from the main page's top bar as "Modo avanzado (experimental)", carries an "Experimental" banner and asks search engines not to index it. It reports the same topics as MeteoPiura (meteopiura.pages.dev, MIT licence), but every section reads the original source; MeteoPiura's data files are not used. Most data are read by the visitor's browser from public, keyless services that accept cross-site requests, and cached for 10 minutes in the tab:

- **SENAMHI Observatorio service** (`https://servicios.senamhi.gob.pe/api/`): numbered weather warnings by location (`risks/weather-warnings/by-location`), current weather at the nearest station (`station/stations/current-weather`), daily rain by station (`meteorology/observations/dates` and `meteorology/observations?variable=PREC&department=`), hydrological stations of zonal office 01 (`hydrology/stations?product=MONITORING&zone=01`), hourly hydrograms with thresholds (`hydrology/stations/{code}/hydrogram?type=HOURLY&variable=FLOW|LEVEL`) and reservoirs (`hydrology/reservoirs`, `hydrology/reservoirs/summary`). The river section and the semáforo use the hourly hydrograms; the manual reading in `senamhi_manual.json` is the fallback.
- **UDEP** (`https://ecrmm.udep.edu.pe/api/latest` and `api/historical?type=Rain&preset=24h`): latest values and 24 h rain of each gauge. The radar stays a link.
- **Written by `refresh.py`:** METAR of Piura, Talara, Tumbes and Chiclayo (`metar_norte()`; Tumbes closes at night and its first report carries the night's rain, flagged as `tras_cierre`), 35 days of complete daily rain at Piura airport for the model check (`metar.archivo`), and the GOES-19 image.
- **Open-Meteo**: three models by town and the model check (forecast issued a day earlier against the airport, day by day).

With permission from UDEP, the Gobierno Regional de Piura and CDC-MINSA (18 Dec 2026, as reported by the site owner):

- **UDEP radar:** the advanced page shows UDEP's live image and 3-hour animation (served by UDEP); the workflow now runs with `UDEP_MODE=live`, so the main page hotlinks the radar too.
- **GORE Piura daily report** (`gore()` in `refresh.py`): the daily CSV of the Chira-Piura system at `https://servicios.regionpiura.gob.pe/datosh/csv/AAAA-MM-DD` (list at `datosh/data/AAAA/M`), every report since 1 Nov 2026 kept in `gore.archivo` (each run downloads only the missing days and the last two). It covers the dams and canals run by PECHP.
- **Dengue** (`dengue()`): the national summary of CDC-MINSA's weekly bulletin (`https://www.dge.gob.pe/portal/docs/vigilancia/sala/AAAA/SEnn/dengue.pdf`, about 15 MB). The file is downloaded only when a newer week appears; its department tables are images, so the page links the dashboard for that detail.
- **NOAA CPC El Niño indices** (`https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for`): weekly Niño 1+2 and Niño 3.4 sea surface temperature and anomaly (OISST.v2.1, base 1991-2020), read on each run (`elnino` in `data.json`, tenths of a degree, one value per week). NOAA usually adds a week on Mondays. The file sends no CORS header, so the visitor's browser cannot read it directly.
- **NOAA OISST v2.1 daily analysis** (AWS open data): mean of the last seven days minus the 1991-2020 mean in `scripts/sst_clim_1991_2020.npz` (built once by `scripts/sst_climatology.py`), drawn as a map of the tropical Pacific and of the coast of Peru and Ecuador (`sstmap` in `data.json`). Downloaded again only when NOAA adds a day.
- **COER Piura** publishes statements, not a data file; its river figures come from SENAMHI and PECHP, already shown.

**Dam and river history:** the useful volume of Poechos, San Lorenzo, Tinajones and Gallito Ciego comes from the Observatorio service (`hydrology/reservoirs/summary?from=D&to=D&sector=NORTE`, ANA data). The service does not answer GitHub's runners (timeouts in the 19 Dec run), so the visitor's browser asks for one day in two since 1 Nov 2026 plus the last three days, and keeps past days in `localStorage` (`lp-presas`); Poechos uses the GORE report's daily volume first and SENAMHI only for missing days. The page charts each dam's volume with the rain upstream on the same date axis (stacked panels, never a second y axis); the Los Ejidos and Sullana diversion dams publish no volume, so their selector entries show the GORE pool level (on its own range, not from zero) and the flow below the dam: GORE gauges for Poechos and San Lorenzo, Open-Meteo modelled rain for Tinajones and Gallito Ciego (labelled as an estimate). It also charts the daily maximum and mean flow of the GORE flow points, including the Los Ejidos and Sullana diversion dams, against SENAMHI's yellow, orange and red thresholds for the same reach, and the hourly hydrogram of any zonal-office station with its thresholds. Last year's volume on the same date comes from `hydrology/reservoirs/{code}/report?date=`.

**Visuals:** every section has a chart or graphic built in plain SVG/HTML with the validated palette (series blue, orange, aqua; SENAMHI yellow, orange and red only for warning levels): sparklines and gauges in the summary tiles, a warning-level ladder, nowcast blocks and a warnings timeline, river small multiples with thresholds, reservoir tanks with last year's mark, a rain map and bar ranking, UDEP hour-by-hour bars, airport hourly and daily rain, temperature ranges, grouped model bars, model error bars, dengue cases by year (from the bulletin's yearly table, `dengue.por_anio`) a source-health panel, an hour-by-hour rain-probability heatmap and an accumulated-rain fan chart (10th–90th and 25th–75th percentiles of the ensemble members) for the chosen town, the three river stations overlaid to show the flood wave travelling downstream, a three-week threshold calendar for every SENAMHI station, and a season rain calendar of the GORE gauges and the airport since 1 Nov. Threshold charts share one scale switch: up to the red threshold, or fitted to the flow. Flow and station charts default to the last three weeks, using SENAMHI's daily hydrogram (`hydrogram?type=DAILY`: maximum, minimum and mean of each day of the hydrological year), with a shared switch to zoom to the last 4 days or the last day (hourly data); charts with daily data only (GORE flow points, dams) offer 4 days and 3 weeks.

**Refresh button:** it re-queries, from the visitor's browser, every source that accepts browser requests (SENAMHI Observatorio, UDEP, Open-Meteo); the semáforo's hydrological warnings now come from the Observatorio's `hydrology/warnings` in the browser, with the IDESEP copy in `data.json` as fallback. METAR (aviationweather.gov), IDESEP, GORE and CDC-MINSA refuse cross-site requests (checked from the site's origin on 19 Dec 2026), so airports, the 24 h rain warning, the nowcast, the GORE report, dengue and the processed GOES image still come from the hourly GitHub job.

The page also has a summary strip, a sticky section bar, a refresh button that keeps the reading position, a light/dark/automatic theme switch, a remembered department choice, maps that start only when scrolled to, a reminder after 15 minutes open, retry buttons when a service fails and a back-to-top button. The Observatorio service gives Tambogrande thresholds of 500/700/1,200 m³/s, while the PHISIS platform shows 760/1,100/1,600; the page uses the service's values with its data and says so in a note.

A copy of the site before the advanced mode is in `respaldos/2026-12-18/` (commit fd0ce98).

## Cost

Nothing. GitHub Actions minutes are free for public repositories, and GitHub Pages hosting is free. All data sources are open and need no registration.

## Setup (about 10 minutes, one time)

1. **Create a public repository.** Create a GitHub account if you don't have one, then click **New repository**. Name it, for example `lluvia-piura`, set it to **Public**, and create it.
2. **Upload these files.** In the new repository, choose **Add file → Upload files**. Drag in everything in this folder, keeping the folder structure (`site/`, `scripts/`, `.github/workflows/`), and commit.
   - The `.github` folder is hidden on most computers. If drag-and-drop skips it, create the file through **Add file → Create new file**: type the path `.github/workflows/actualizar.yml` and paste in the file's contents.
3. **Turn on Pages.** Go to **Settings → Pages → Build and deployment → Source**, and select **GitHub Actions**.
4. **Run it once.** Go to **Actions → Actualizar sitio → Run workflow**. After 3–6 minutes the site is live at `https://<your-user>.github.io/lluvia-piura/`.

The workflow finds the site's own address automatically. If a data source fails during a later run, the site keeps that source's previous data, clearly flagged, instead of losing it. Set a `SITE_URL` repository variable only if you later move the site to a custom domain.

A disclaimer pop-up appears when the page loads. It returns every 24 hours per browser, and the full disclaimer stays at the bottom of the page.

From then on the site tries to update itself every hour (at minute 17). GitHub often starts scheduled runs late or skips them, so hourly attempts keep the data fresh. ECMWF publishes a new run only twice a day; between runs, the script reuses the forecast it already downloaded instead of fetching it again. To change the frequency, edit the `cron` line in `.github/workflows/actualizar.yml`.

## Updating the SENAMHI box (by hand)

SENAMHI's numbered national avisos have no open service, and its website blocks automated access, so the box is maintained by a person. (The 24 h warning, nowcasting and hydrological warnings are read automatically from SENAMHI's open services.) Edit `scripts/senamhi_manual.json` directly on GitHub (the pencil icon), then commit. The site rebuilds within minutes.

To show a warning, replace `"aviso": null` with an object like this:

```json
"aviso": {
  "numero": "Aviso N° 000-2026",
  "nivel": "Nivel naranja",
  "vigencia_inicio_utc": "2026-11-28T18:00",
  "vigencia_fin_utc": "2026-11-30T05:00",
  "texto": "Lluvias de moderada a fuerte intensidad en la costa de Piura.",
  "fuente_url": "https://www.senamhi.gob.pe/..."
}
```

Then set `"status": "verified"` and update `"verified_at_utc"` (UTC = Lima time + 5 hours). Only enter a warning you have read on SENAMHI's own site, or one a reliable outlet quotes by number.

The page enforces three safeguards:
- It hides the warning automatically once its validity ends.
- It marks the box as unverified when the last review is more than 24 hours old.
- It flags the ENFEN statement as possibly outdated after 16 days.

### River flow (by hand)

The `rio` block in `senamhi_manual.json` holds the flow at Puente Eguiguren, Tambogrande and Puente Ñácara, read from SENAMHI's hydrological monitoring page (Dirección Zonal 01, station, then "Datos Horarios" under the chart). Update `leido_lima` (Lima time of the reading), add the latest pairs to each `serie` (Lima time, m³/s; keep the last 48 hours, at least one every 3 hours) and update `pico` if the chart shows a new maximum. The plain-language page hides the block when `leido_lima` is more than 24 hours old.

## The UDEP radar

The radar images belong to the Estación Científica Ramón Mugica Martínez (Universidad de Piura). By default (`UDEP_MODE=link`), the site only links to UDEP's live page.

If UDEP authorises it, add the repository variable `UDEP_MODE` with the value `live`. Visitors' browsers then load the image straight from UDEP's server and refresh it every 2 minutes, so it is genuinely current. Nothing is copied. The `snapshot` mode copies the image into the site at build time; it is meant only for private previews, because a twice-daily copy of "rain now" goes stale.

## What happens when something fails

Every run checks each source and writes the results to the **Estado de los datos** panel:
- **Completeness:** all 15 ECMWF fields arrived, all 143 map cells and all 30 forecast days have data, and the satellite image has valid pixels.
- **Freshness**, computed in the visitor's browser: the age of the ECMWF run, the satellite image, the SENAMHI review and the page itself.

If a source fails, its previous data is kept and flagged as carried over. If ECMWF, GloFAS and GOES all fail at once, the run stops and the previous version of the site stays online. A banner warns visitors when the data is more than 13 hours old.

Known operational risks:
- **Open-Meteo**, which serves the GloFAS data, limits free requests by IP address, and GitHub's runners share IP addresses.
- **GitHub may delay scheduled runs** at busy times.
- **ECMWF downloads** fall back to ECMWF's AWS, Azure and Google mirrors when its main server is unavailable.
- **Inactivity.** GitHub disables scheduled workflows in public repositories after 60 days without activity. A small weekly commit (`.last_run`) prevents this.

## Method in brief

Full details are in the page's technical notes (Notas técnicas) and in `AUDIT.md`.

- **Rain:** ECMWF IFS ensemble probability products (`tpg1/10/20/50`), 0.25° open-data grid, in 24 h windows from 07:00 to 07:00 Lima time. The city value is a bilinear interpolation. The basin value is the mean of 12 grid-point probabilities inside a rectangle approximating the upper basin.
- **River:** GloFAS v4 (HTESSEL + LISFLOOD, 0.05°), served through Open-Meteo, at grid cell 5.175°S, 80.675°W. The model misjudges both the size and the timing of Piura floods, so the forecast is compared with the model's **own** return levels (1997–2025, Gringorten plotting positions), not with the measured 1,900 m³/s threshold. `scripts/glofas_climatology.json` holds the annual maxima used.
- **Satellite:** GOES-19 band 13 (10.3 µm). The share of the area within 50 km of the city with cloud tops below −50 °C.

## Licences and attribution

- **ECMWF open data:** CC BY 4.0.
- **GloFAS (Copernicus Emergency Management Service) via Open-Meteo:** CC BY 4.0.
- **NOAA GOES-19 imagery:** public domain.
- **SENAMHI open services** (IDESEP GeoServer, declared open access on SENAMHI's interoperability platform): attributed to SENAMHI on the page.
- **Piura airport METAR** (CORPAC), via NOAA's Aviation Weather Center: public domain.
- **Open-Meteo ensemble API** (plain-language page): CC BY 4.0, free for non-commercial use.
- **OpenStreetMap** base map (plain-language page and advanced mode) and river course (advanced mode): © OpenStreetMap contributors, ODbL.
- **Open-Meteo forecast and Previous Runs APIs** (advanced mode): CC BY 4.0.
- **SENAMHI Observatorio and UDEP services** (advanced mode): attributed on the page.
- **Windy** satellite view (advanced mode): public embed.
- **MeteoPiura** (advanced mode: semáforo rules, the model-check idea and the simplified river file): © 2026 Renzo García Farfán, MIT licence.
- **SENAMHI, ENFEN and UDEP** content is linked or quoted with attribution.

The site is independent and unofficial; see the disclaimer on the page.
