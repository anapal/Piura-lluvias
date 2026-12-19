# Audit log: Lluvia en Piura (27 Nov 2026)

This audit was a line-by-line review of the page and the data pipeline for factual errors, misstatements, false precision and methodological weaknesses. All items below have been fixed in this version unless marked *open*.

Severity: **H** = could mislead a reader's decisions · **M** = inaccurate or unclear · **L** = presentation or consistency.

## Methodology

| # | Component | Finding | Sev. | Fix |
|---|---|---|---|---|
| 1 | River chart | The measured flood threshold (1,900 m³/s, ANIN 2025) was drawn on a chart of *simulated* flow. Checks against observed floods show the model misjudges both size and timing: on 27 Mar 2017 (the day the river overflowed) it simulated 1,467 m³/s against 3,100–3,468 measured, and its 2017 peak fell on 10 Mar. On 16 Mar 2023 it simulated 795 m³/s against 1,664 measured at Puente Sánchez Cerro. | H | Removed the measured threshold from the chart. The forecast is now compared with the model's own 2-, 5- and 20-year return levels (481 / 1,239 / 2,704 m³/s, from the 1997–2025 annual maxima, Gringorten). Notes 14–15 explain why. |
| 2 | River text | "The model tends to fall short in large floods" rested partly on 1998. Measured 1998 peaks vary by source (3,367 to about 4,400 m³/s) while the model gives 4,570, so 1998 cannot support the claim. | M | The claim now rests only on the 2017 and 2023 same-day comparisons. The 2017 measured value is given as a range by source (3,100–3,468), not "about 3,200". |
| 3 | River tile | "Probable peak in 10 days" was in fact the highest daily ensemble *median*. "Today" used `river_discharge`, whose meaning on forecast days is not documented. | M | Relabelled "highest median in 10 days". "Today" now uses the ensemble median, and both values are placed against the model's return levels. |
| 4 | Basin probability | Labelled "probability of ≥ 20 mm", but it is the *mean of 12 grid-point probabilities*. That is not the probability that basin-average rain exceeds 20 mm, which is usually lower. | H | Relabelled "probabilidad media … en 12 puntos", with the highest single point shown. Note 5 explains the difference. |
| 5 | Headline | The "alta / moderada / baja" labels (≥60 / 30–59 / <30 %) were our own, undisclosed, and open to confusion with SENAMHI's yellow / orange / red levels. | H | Disclosed in note 6 as this site's own classification, distinct from SENAMHI levels. |
| 6 | 24 h windows | Windows start at the model's base time (00/12 UTC), not at publication time, so the first window is partly over by the time anyone reads it. The table header hard-coded "07:00 a 07:00", which is wrong for 00 UTC runs. | M | Note 3 added. Window times are now read from the data. |
| 7 | Grid resolution | "Each cell is about 28 km; the model cannot…" blurred two things: the model computes at about 9 km, and the open data comes on a 0.25° grid by interpolation. Values are point values, not area averages. | M | Note 2 corrected. Map cells are described as centred on grid points. |
| 8 | City value | The bilinear interpolation of four grid points was not disclosed. | L | Note 4. |
| 9 | Satellite tile | "No storms" overstated what the instrument shows: infrared measures cloud-top temperature, not rain, and rain can fall from warmer clouds. On a twice-daily site, the image is also not current. | H | The tile now shows the share of the area with tops below −50 °C, plus the coldest top. The image age is shown everywhere, with a link to NOAA's near-real-time viewer. Note 11 covers the threshold, parallax and age. |
| 10 | Radar | A "rain now" snapshot republished only twice a day would be up to 12 hours old and still read as current. | H | The public site links to UDEP's live page (default) or loads UDEP's live image directly (with permission). Snapshot mode is kept only for private previews, with its age stated. |
| 11 | Radar caveats | The page had none on rain-rate estimation, X-band attenuation, beam height or coverage. | M | Note 10 (beam centre about 2 km above the radar at 70 km, 1.5° elevation; coverage 70–100 km by source). |
| 12 | ECMWF justification | "Best global centre" was stated without nuance. ECMWF's own evaluations show a clear lead for the large-scale flow, while other centres sometimes match or beat it for surface variables at short range. | M | Note 1 rewritten with that nuance and its source, and it states that AIFS-ENS is not used. |
| 13 | River caveats | Daily means against instantaneous peaks, the grid cell being about 5 km west of the centre, lower-resolution forcing on days 16–30, and Chira–Piura transfers and Los Ejidos diversions were not mentioned. | M | Notes 13 and 15. |

## Facts and wording

| # | Component | Finding | Sev. | Fix |
|---|---|---|---|---|
| 14 | 14 mm reference | "4 November" was imprecise. | L | Now "21:00 on 3 Nov to 05:45 on 4 Nov 2026, Miraflores station (SENAMHI)" (note 7). |
| 15 | Numbers | `Intl es-PE` printed "1,900" with a comma for thousands, while the text used commas for decimals ("0,25°"). A reader could take "1,239" for 1.239. | M | One convention: no thousands separator below 10,000, decimal comma throughout. |
| 16 | SENAMHI box | No expiry logic: an old warning could stay up indefinitely. The WhatsApp line was unsourced. An earlier message named a zonal director who has since been replaced (Héctor Yauri Quispe is director per PerúCheck, 18 Nov 2026). | H | The warning is hidden once its validity ends, and the box shows "not verified" after 24 h. The phone line is attributed to DZ1 bulletins with a "verify" note. No personal names on the page. |
| 17 | ENFEN | No indication of how old the statement was. | M | Statement date and review date shown; flagged after 16 days. |
| 18 | Map | "Departamento de Piura" was wrong, because the frame includes neighbouring areas. The basin box was not marked as approximate. Huancabamba was shown although it drains to the Amazon. | L | "Región de Piura y alrededores", "Cuenca alta (aprox.)", Huancabamba removed. Coastline and town positions are marked approximate (note 12). The legend states that cells under 10 % are uncoloured. |
| 19 | Satellite legend | The legend implied colours start at −25 °C, while the colour scale fades in from 0 °C. | L | "desde −25 °C" (colours become visible at about −24 °C). |
| 20 | Safety advice | The safety tips were not attributed. | L | Reworded and attributed to "recomendaciones difundidas por las autoridades". |

## Data integrity and transparency

| # | Finding | Sev. | Fix |
|---|---|---|---|
| 21 | No completeness or freshness checks; a silent failure would have looked like valid data. | H | A health panel with per-source checks (fields received against expected, values in range, cells and days with data, valid pixels, server used) and freshness checks computed in the visitor's browser. Failures carry over the previous data, flagged as such; a banner appears for stale data or errors; the run aborts if all core sources fail. |
| 22 | Single download source for ECMWF. | M | Falls back to ECMWF's AWS, Azure and Google mirrors. |
| 23 | Disclaimers were limited to a single footer line. | H | Added a top banner, an "Aviso" line in every section, a full disclaimer (unofficial, no warranty, not for safety decisions, providers do not endorse), and licence attribution. |
| 24 | UDEP imagery was copied without permission. | H | The public default is link-only. `live` mode is available once UDEP authorises it. |

## Revision of 28 Nov 2026 (after user report)

| # | Component | Finding | Sev. | Fix |
|---|---|---|---|---|
| 25 | Headline and tiles | The site led with the probability of **20 mm or more** (30 %) and never showed the probability of **any rain**. Readers took 30 % as "chance of rain" on a day when SENAMHI had warned that rain was near-certain. The same ECMWF run gave 99–100 % for 1 mm or more at the city grid points. | H | Added the 1 mm threshold. The headline and first tile now state the chance of rain, with heavy rain (20 mm or more) shown separately. Notes 2 and 6 rewritten. |
| 26 | 24 h windows | With the 00 UTC run, the first window ran 19:00 to 19:00 Lima, so "today" excluded tonight, when rain usually falls. | H | Windows are now always 07:00 to 07:00 Lima (steps 12-36… for the 00 UTC run, 0-24… for the 12 UTC run). Note 3 rewritten. |

| 27 | River chart | The user asked for a model-equivalent line at about 1,400–1,500 m³/s, based on a 20–30 % peak-to-peak underestimate. Same-day comparisons show a much larger gap (the model gives 42–48 % of measured flow on flood days), so a line at 1,400–1,500 would understate the risk of forecasts around 800–1,400. | H | Drew a shaded **equivalence band** from 800 to 1,600 m³/s, computed in `refresh.py` from the two floods (lower edge from the same-day ratio, upper edge from the peak-to-peak ratio). Forecasts that enter the band are flagged in the tile and in the daily table. Note 15 rewritten. |
| 28 | River caveats | The Maray transfer (670 m³/s in March 2017) and the Los Ejidos diversions were mentioned only in a note. | M | Stated in the section's warning line, together with the plan to build a forecast based on SENAMHI measurements. The 2017 measured flow is given as 3,100–3,500 m³/s, depending on the source. |
| 29 | SENAMHI box | The box held no aviso while SENAMHI's national Aviso N° 486 (red, precipitation on the northern coast, 27–29 Nov) was in force. Its colour is the maximum level anywhere in the country, and its rainfall ranges (5–100 mm/day) cover the whole northern coast, so neither describes the city on its own. | H | Entered Aviso 486 from the SENAMHI page. Added an optional per-day field with the level for Piura city, read by hand from the aviso's map (28 Nov orange across the city; 29 Nov the orange/yellow boundary crosses it). The regional ranges are labelled as such, past days are hidden automatically, and SENAMHI's level definitions are shown. Note 8 extended. |
| 30 | Update schedule | GitHub started the twice-daily runs 5 to 9 hours late, and one had not started after more than 9 hours, so the site showed data up to 15 hours old. | H | The workflow now tries every hour. Between ECMWF runs, the script reuses the run already downloaded (with its checks) instead of fetching it again, and a new check warns if the run is more than 22 hours old. The weekly keep-alive commit is limited to one per Monday. Notes 11 and 17 updated. |

## Revision of 3 Dec 2026 (plain-language page, test version)

| # | Component | Finding | Sev. | Fix |
|---|---|---|---|---|
| 31 | SENAMHI data | The 24 h rain warning, the very-short-term rain warning (nowcasting) and the hydrological warnings were available only on SENAMHI's web pages, so they were missing from the site. | M | SENAMHI publishes them through its interoperability platform as open OGC services ("acceso libre", IDESEP GeoServer). `refresh.py` now queries three layers each hour: `g_prono_pp_24h:view_aviso24h` (level at the city centre), `g_dbphisis:aviso_hidro_pub` (warnings in the department of Piura) and `g_nowcasting:view_nowcasting` (newest run with data, then the highest level touching the urban area now, at +1 h and at +2 h). The SENAMHI REST API was not used: it needs an approved account, a key and registered server IPs. |
| 32 | Nowcasting runs | A run that does not exist yet returns an empty result, identical to "no rain". | M | The script takes the newest run whose analysis has at least one feature anywhere in Peru (about 850 per run when published), scanning back up to 2 hours in 10-minute steps. The page hides the block when the analysis is more than about 100 minutes old. SENAMHI labels the product as referential and under calibration; the page says so. |
| 33 | Hydrological warning times | `fecha_hora` carries a "Z" suffix but its time zone is not documented. | L | First shown as a date only. On 4 Dec a warning stamped 2026-12-05T00:00Z was already published at 20:19 Lima time on 4 Dec, so the stamp must be UTC; the page now converts it to Lima time and shows date and hour. |
| 34 | Rain now | The site had no observation of rain at the time of reading. | M | Hourly METAR from Piura airport (SPUR) via NOAA's Aviation Weather Center; the PPxxx remark gives rain in the last hour (tenths of mm). One point only: the page says so and links the UDEP radar. |
| 36 | Rain per day | The plain-language page showed only the last 12 hours of measured rain. | L | Daily totals for the last 7 days and today, summed from the hourly METAR reports (Lima calendar day; the value of each report belongs to the hour ending at it; a trace counts as 0). Days with fewer than 20 hourly reports are marked, because the sum then falls short. |
| 35 | River flow | Measured flow at Puente Eguiguren and Ñácara is shown only as an interactive chart on SENAMHI's site, with no open service. | M | Copied by hand into `senamhi_manual.json` (`rio` block). The page hides it when the reading is more than 24 hours old and explains how to read the chart on SENAMHI's site. |

## Revision of 18 Dec 2026 (advanced mode, experimental)

| # | Component | Finding | Sev. | Fix |
|---|---|---|---|---|
| 37 | Scope | The user asked to reverse-engineer MeteoPiura and add its features as an advanced mode. Its source is public (MIT), so it was reviewed with ordinary repository tools. Its river points, reservoir data and SENAMHI station rain come from automated browsers and a personal computer, not from open services. | M | Only open-source features were added (see README, "Advanced mode"); the rest is listed on the page with the reason. |
| 38 | Semáforo | MeteoPiura's light ignores SENAMHI's forecast warning, so it can show green on a day with a red 24 h warning. | M | Measured conditions and SENAMHI's warning are shown side by side, with a sentence explaining that they can differ. |
| 39 | Airport rain | Tumbes airport closes at night; its first morning report carried 67.2 mm for the whole night (PP672 "EN LA NOCHE"), which a per-hour reading would misstate. | M | Reports after a gap of more than 1.6 h are flagged (`tras_cierre`) and the page states the period. |
| 40 | Model check | MeteoPiura compares 30-day totals of each model's analysis with observations, which says little about forecast skill. | M | Forecasts issued about a day earlier (Previous Runs API) are compared day by day: total, difference of the total, mean absolute daily error and rain days (≥ 1 mm) hit, missed and false. The page warns that it is one point and a short period. |
| 41 | Backup | Pushing a backup tag and branch to GitHub was refused by the session's proxy (HTTP 403). | L | The site before the change is copied in `respaldos/2026-12-18/` (not published) and recorded as commit fd0ce98. |

| 42 | Advanced mode sources | The user asked to report everything MeteoPiura reports, then to read the original sources instead of MeteoPiura's files, noting that they allow automated access. SENAMHI's Observatorio service and UDEP's API answered keyless requests from the site's own origin (cross-site requests allowed; no robots.txt on the SENAMHI service). | M | Both are read by the visitor's browser with a 10-minute cache; nothing goes through MeteoPiura. CDC-MINSA's dengue room is a Shiny dashboard with no data service, so it is linked, as are GORE, PECHP and COER reports. |
| 43 | River thresholds | The Observatorio service gives Tambogrande 500/700/1,200 m³/s (the COER values) while PHISIS shows 760/1,100/1,600, and Ñácara 500/800/1,100 against 647/830/1,100; Eguiguren's orange is 1,300 in the service and 1,290 in the manual file. | M | The advanced page uses the service's thresholds with the service's data and notes the difference. The plain page still uses the PHISIS values from the manual file. |

| 44 | Permissions | The site owner reported permission from UDEP, GORE Piura and CDC-MINSA (18 Dec 2026). | M | UDEP radar shown live (workflow default `UDEP_MODE=live`); GORE daily CSV and the CDC weekly bulletin summary read by `refresh.py` (`gore`, `dengue`). Neither service accepts cross-site requests, so they run in the hourly job; if GitHub's runners cannot reach them, the page says the data are unavailable. |
| 45 | Dengue detail | The weekly bulletin's department tables are images; text holds only national figures. The Shiny dashboard has no data service. | L | National summary only, with links to the dashboard and the bulletin. |

| 46 | Dam history | The user asked to see each dam's evolution against upstream rain. The Observatorio service gives the volume of a single date (`summary?from=D&to=D`) but no series, and the GORE report holds Poechos's inflow, outflow and upstream gauges only day by day. | M | `gore()` archives the GORE report from 1 Nov 2026. A server-side archive of the SENAMHI volume (`presas()`) timed out from GitHub's runners and was removed: the browser asks for one day in two and keeps past days locally, and Poechos is completed with the GORE daily volume; the page draws volume, flows and upstream rain as stacked panels on one date axis. Tinajones and Gallito Ciego have no upstream gauge in the site's sources, so their rain is Open-Meteo's estimate, labelled as such. |
| 47 | Thresholds on daily data | SENAMHI's thresholds apply to hourly flow; the GORE report gives 24-hour mean and maximum. Los Ejidos and Sullana have no SENAMHI station of their own. | M | Daily charts compare SENAMHI's thresholds with the 24-hour maximum and say so; Los Ejidos (Puente Sánchez Cerro) uses Puente Eguiguren's thresholds and Sullana uses Puente Simón Rodríguez's, both stated in the notes. |
| 48 | Dengue years | The bulletin's yearly table header ("2012 … 2026*") follows another "2026", so a first parser read the years one position off (2017's 68,290 cases labelled 2016). | M | The header is matched with its trailing asterisk; the series now aligns 2012–2026. |

## Open items

- **National SENAMHI avisos and river flow are still manual.** The numbered national avisos and the measured river flow have no open service; both depend on a person updating `senamhi_manual.json`. The 24 h rain warning, nowcasting and hydrological warnings are automated since 3 Dec (items 31–33).
- **The river model is uncorrected.** A proper bias correction (quantile mapping) needs SENAMHI's measured daily series at Sánchez Cerro. Until then, the river panel is a trend indicator only.
- **The 20-year return level rests on 29 years of data.** Treat it as indicative.
- **Town coordinates are approximate.** Verify them before relying on map positions.
- **Open-Meteo dependency.** If the free API rate-limits GitHub's shared runners, switch to Copernicus EWDS (free account and API key, stored as a repository secret).
