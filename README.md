# Arealdække – QGIS-plugin (v6.0)

Arealfordeling pr. ejendom set oppefra – bygning, befæstet, græs, hæk/bede/bytræer,
krat og trægrupper, store træer og vand – ud fra åbne data fra Datafordeleren
(Matriklen, GeoDanmark, Danmarks Højdemodel, GeoDanmark Ortofoto forår).
QGIS-udgaven af `arealdaekke_v5_9.py`: **samme beregning og samme filer**, men kørt fra
QGIS' Værktøjskasse, med lagene lagt direkte i projektet.

## Installation i QGIS (3.28 eller nyere)

1. *Plugins → Administrér og installér plugins → Installér fra ZIP* → vælg
   `arealdaekke_v6_0.zip`.
2. Plugin'et bruger scipy, shapely (2.x) og openpyxl. Mangler en af dem, siger værktøjet
   det. Installér dem (Windows) i **OSGeo4W Shell** fra Start-menuen:
   ```bash
   python -m pip install scipy shapely openpyxl
   ```
   og genstart QGIS.
3. Gratis API-nøgle: portal.datafordeler.dk. Skriv den i værktøjet (sæt flueben i
   *Husk nøglen*), eller sæt miljøvariablen `DATAFORDELER_APIKEY`.

## Brug

*Værktøjskasse → Arealdække* (eller menuen *Plugins → Arealdække*):

| Værktøj | Svarer til i v5.9 |
|---|---|
| **Arealdække pr. ejendom** – BFE-nummer, ejerlav + matrikelnr., matrikelliste (CSV) eller eget polygonlag | menuvalg 1 og 2, `--bfe`, `--matrikelliste`, `--polygoner` |
| **Genberegn Excel fra rettet GeoPackage** | menuvalg g, `--genberegn` |
| **Test forbindelsen til Datafordeleren** | menuvalg t, `--test-forbindelse` |

Avancerede parametre: mellemlag (nDSM, NDVI …), Otsu-tærskel, lokalt bygningslag,
kalibreringspunkter (`--gem-mellemlag`, `--ndvi-otsu`, `--bygninger`,
`--kalibreringspunkter`).

Resultater i `resultatmappe/<navn>/`: `<navn>_v6_0_arealer.xlsx`,
`_arealdaekke.gpkg` (arealdaekke, natur, naturorienteret, matrikel, centrum),
`_arealdaekke.tif`, `_log.json` (+ mellemlag). Lagene lægges i en gruppe i projektet.

**Ret resultatet:** slå redigering til på *arealdaekke*, vælg klasse i feltet *kode*
(rulleliste; *klasse* og *areal_m2* opdateres selv), tegn naturorienteret græs i
*naturorienteret*, gem, og kør *Genberegn Excel fra rettet GeoPackage*.
Signaturforklaringen i projektet opdateres automatisk.

Hvad er nyt i forhold til v5.9: ingen konsolvindue; lag fra en tidligere kørsel af samme
ejendom erstattes i projektet (kørslen stopper, hvis der er ugemte rettelser); Annullér
virker undervejs; plugin'et kræver ikke geopandas, rasterio, pandas eller Pillow.

## Udvikling i Claude Code

Se `CLAUDE.md` for arkitektur og regler. Kort:

```bash
sudo bash scripts/opsaetning.sh
```

```bash
bash scripts/test.sh
```

```bash
python3 scripts/byg_zip.py
```

Testene kører uden API-nøgle mod en syntetisk ejendom (`tests/syntetisk.py`), og
`tests/test_mod_v5_9.py` sikrer, at klassekort, polygonarealer og Excel-tal er identiske
med kommandolinjeudgaven. `tests/test_qgis.py` kører værktøjerne i en headless QGIS.

Kildeangivelse: *Indeholder data fra Klimadatastyrelsen (Matriklen, GeoDanmark, Danmarks
Højdemodel, GeoDanmark Ortofoto)* + årstal.
