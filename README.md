# Arealdække – QGIS-plugin (v6.5)

Arealfordeling pr. ejendom set oppefra – bygning, befæstet, græs, hæk/bede/bytræer,
krat og trægrupper, store træer og vand – ud fra åbne data fra Datafordeleren
(Matriklen, GeoDanmark, Danmarks Højdemodel, GeoDanmark Ortofoto forår).
QGIS-udgaven af `arealdaekke_v5_9.py`: **samme beregning og samme filer**, men kørt fra
QGIS' Værktøjskasse, med lagene lagt direkte i projektet.

## Installation i QGIS (3.28 eller nyere)

1. *Plugins → Administrér og installér plugins → Installér fra ZIP* → vælg
   `arealdaekke_v6_5.zip`.
2. Plugin'et bruger scipy, shapely (2.x) og openpyxl. Mangler en af dem, siger værktøjet
   det. Installér dem (Windows) i **OSGeo4W Shell** fra Start-menuen:
   ```bash
   python -m pip install scipy shapely openpyxl
   ```
   og genstart QGIS.
3. Gratis API-nøgle: portal.datafordeler.dk. Angiv den én gang under *Plugins →
   Arealdække → Datafordeler-nøgle …* (skjult indtastning), eller sæt miljøvariablen
   `DATAFORDELER_APIKEY`. Nøglen er bevidst ikke et felt i værktøjerne: QGIS skriver alle
   værktøjsparametre i loggen og i Processing-historikken.

## Brug

*Værktøjskasse → Arealdække* (eller menuen *Plugins → Arealdække*):

| Værktøj | Svarer til i v5.9 |
|---|---|
| **Arealdække pr. ejendom** – BFE-nummer, ejerlav + matrikelnr., matrikelliste (CSV) eller eget polygonlag | menuvalg 1 og 2, `--bfe`, `--matrikelliste`, `--polygoner` |
| **Genberegn Excel fra rettet GeoPackage** | menuvalg g, `--genberegn` |
| **Test forbindelsen til Datafordeleren** | menuvalg t, `--test-forbindelse` |
| **Naturkontekst og trædesten** (nyt i 6.1) – køres på en `_arealdaekke.gpkg` | – |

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

### Naturkontekst og trædesten

Grundlag for anbefalinger af tiltag på ejendommen, set som trædesten i landskabet.
Inddata: arealdække-GeoPackagen + Miljøportalen (§3-natur, beskyttede vandløb,
sten- og jorddiger, Natura 2000, fredninger – åben WFS, ingen nøgle) + GeoDanmark
(skov, sø, vandløb) og Danmarks Højdemodel/ortofoto (hegn) med Datafordeler-nøglen.
Uden nøgle bruges kun Miljøportalen (værktøjet siger det i loggen).

- **Nærmeste habitater** pr. type (overdrev/hede, eng/mose, sø/vandhul, skov/krat) med
  afstand, retning og buffer (250/500/1000 m).
- **Trædesten** pr. artsgruppe: hvor mange adskilte habitatgrupper inden for gruppens
  rækkevidde pladsen kan binde sammen, og hvilke trædestenshabitater der giver mening.
- **Ledelinjer** (hæk/læhegn/trærække fundet fra højdemodel + NDVI, skovbryn, diger,
  vandløb) og **forslag**: luk huller ≤ 60 m, ny ledelinje gennem pladsen (billigste
  rute uden om bygninger/befæstet), beplant skel.
- Forslag gælder kun pladsens egen grund; huller i ledelinjer på naboens areal står
  til orientering i laget og arket *Huller uden for matriklen*.
- **Bindinger** (§3, fredning, Natura 2000, beskyttelseslinjer).
- **Terræn på arealet** (højdemodellen, kræver nøgle): lavninger, fugtighedsindeks
  (relativt mål inden for pladsen) og sydvendte skrænter uden skygge.

Resultat ved siden af arealdække-filen: `<navn>_naturkontekst_v1_4.gpkg` og `.xlsx`
(ark: Trædestensmatrix – levestedstype × 300 m / 1 km med status, tiltag og plads til egen vurdering – samt bilagene Nærmeste habitater, Trædesten pr. artsgruppe, Forslag til ledelinjer, Bindinger, Om analysen).
Rækkevidder og trædestenstiltag pr. artsgruppe står i `kontekst_parametre.py`; de er
faglige skøn, som bør vurderes og tilpasses i den konkrete sag.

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
Højdemodel, GeoDanmark Ortofoto)* + årstal; naturkontekst desuden *Miljøstyrelsen /
Danmarks Miljøportal*.
