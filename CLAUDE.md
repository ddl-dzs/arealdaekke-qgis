# Arealdække – QGIS-plugin (udvikles i Claude Code)

QGIS-udgaven af `arealdaekke_v5_9.py`: arealfordeling pr. ejendom (bebygget, befæstet,
grønt, natur) ud fra Datafordeleren. Brugeren er fagspecialist; resultater skal være
fagligt korrekte og reproducerbare. Al tekst til brugeren (log, fejl, hjælp) er på dansk.

## Arkitektur

```
arealdaekke/            ← plugin-mappen (zip'es som den er)
  parametre.py          VERSION (beregning, styrer filnavne), PLUGIN_VERSION (= metadata.txt),
                        P (parametre), URL, LAG, KLASSER, farver. Ingen imports.
  klassifikation.py     celleklassifikation (numpy/scipy) – kopieret uændret fra v5.9
  geo.py                GDAL/OGR: Grid, rasterisering, polygonisering, WCS/WMS-bytes, GPKG-lag
  vektor.py             polygoner (shapely): polygoniser, indsaet_vektorflader, naturlag
  excel.py              tabeller (lister af dicts) og Excel (openpyxl)
  gpkg.py, stil.py      GeoPackage-filen og QML-stile i layer_styles
  datafordeler.py       HTTP (requests), WFS/WCS/WMS, lagvalg, forbindelsestest
  koersel.py            koer_areal / koer_alle / genberegn / kalibrering
  kontekst_parametre.py KONTEKST_VERSION, Miljøportal-lag, HABITATER, LEDELINJER, ARTSGRUPPER, K
  ledelinjer.py         hegn fra nDSM/NDVI (skelet), billigste rute (Dijkstra), MST
  kontekst.py           Naturkontekst og trædesten: data, analyse, forslag, GPKG/Excel
  terraen.py            terrænscreening: lavninger (priority-flood), TWI (MFD), sydskrænter
  algoritmer.py         QGIS Processing-algoritmerne (eneste sted med forretningslogik + qgis)
  provider.py, plugin.py, __init__.py, metadata.txt, icon.svg
tests/
  syntetisk.py          syntetisk ejendom + falsk Datafordeler (ingen nøgle/netværk)
  test_kerne.py         enhedstests
  test_kontekst.py      enhedstests for naturkontekst/ledelinjer
  test_terraen.py       terrænscreening på konstruerede terrænmodeller
  test_mod_v5_9.py      regression: celle-for-celle samme klassekort og samme tal som v5.9
  test_qgis.py          værktøjerne kørt i headless QGIS (prepare → process → postProcess)
  reference/arealdaekke_v5_9.py   kommandolinjeudgaven (facit; ret den ikke)
```

## Regler

- Beregningsmodulerne må **ikke** importere `qgis` (de skal kunne testes med pytest).
  Kun `algoritmer.py`, `provider.py`, `plugin.py` bruger QGIS, og de importerer
  beregningsmodulerne inde i `processAlgorithm` (så manglende scipy giver en pæn besked).
- Aldrig `sys.exit` eller `input()` i plugin'et – rejs `ArealdaekkeFejl`.
- Kun afhængigheder, QGIS har (GDAL, numpy, requests) + scipy, shapely ≥ 2.0, openpyxl.
  Ingen geopandas, rasterio, pandas eller PIL i plugin'et.
- Python 3.9-kompatibel syntaks (QGIS 3.28 LTR på Windows): ingen `match`, ingen `X | Y`
  i typeannoteringer, ingen backslash i f-udtryk.
- `processAlgorithm` kører i en baggrundstråd: rør ikke projekt/lagpanel der. Brug
  `prepareAlgorithm`/`postProcessAlgorithm` (hovedtråden).
- API-nøglen må aldrig logges eller stå i fejlbeskeder – og må derfor ikke være en
  Processing-parameter (QGIS logger alle parametre). Den læses med `apikey_fra()`.
- **Ændres beregningen bevidst** (nye klasser, tærskler, regler): bump `VERSION` i
  `parametre.py` og `version=` i `metadata.txt`, skriv changelog i `metadata.txt`, og
  opdatér `test_mod_v5_9.py` (dokumentér hvilke forskelle der er tilsigtede). Ellers skal
  regressionstesten forblive grøn.
- Ændringer i naturkontekst-analysen: bump `KONTEKST_VERSION` (filnavne) og
  `PLUGIN_VERSION`/`metadata.txt`; arealdækkets `VERSION` røres ikke.

## Kommandoer

```bash
scripts/test.sh                 # alle tests (QGIS headless + reference-venv)
python3 scripts/byg_zip.py      # dist/arealdaekke_v<version>.zip til "Installér fra ZIP"
python3 scripts/installer_lokalt.py   # kopiér plugin'et til QGIS-profilen (lokal maskine)
```

Opsætning af et nyt Linux-miljø (Ubuntu 24.04) – se `scripts/opsaetning.sh`.
Værktøjerne kan også køres headless:
`qgis_process run arealdaekke:genberegn -- GPKG=sti/til/X_arealdaekke.gpkg`.
