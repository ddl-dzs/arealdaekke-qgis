#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
arealdaekke_v5_9.py - Arealfordeling pr. ejendom ud fra åbne danske data
===================================================================

VERSION
  v5.9 (2026-11-18) - Lagkagediagrammet i Excel uden tekster (ingen titel, ingen etiketter med
                      navne eller procent); kun signaturforklaringen med farverne vises.
  v5.8 (2026-11-06) - Hver ejendom får sin egen mappe i resultater (fx resultater\\VKR1\\),
                      så arealdækket og naturkontekst for samme ejendom ligger samlet.
                      Mappen åbnes, når kørslen er færdig. samlet_arealer ligger fortsat i
                      resultater.
  v5.7 (2026-11-04) - Bygninger og søer indsættes med GeoDanmarks præcise kanter
                      (vektorer i stedet for celler). Store træer: hvert træ med top på
                      matriklen og en kronecirkel >= natur_min_areal (100 m²) bliver
                      "Store træer (naturelement)" og vises som cirkel i arealdaekke
                      (lagt oven på græs, befæstet, krat og hæk; aldrig over bygninger og
                      vand). Cirklen kompenserer for, at laserdata og forårsfoto er fra
                      før løvspring; huller mellem grenene i bladløse kroner lukkes
                      (krone_luk_m, 1 m), og kronens areal måles som dens ydre (konvekse)
                      omrids. Kanter: polygon_udglatning_m 1,0 -> 0,5 m.
  v5.6 (2026-10-28) - Beskyttet natur taget ud igen (lag, Excel-ark, forbindelsestest);
                      det klares nu af QGIS-værktøjet beskyttet_natur_vX_Y.py. Alt andet
                      fra v5.5 er uændret.
  v5.5 (2026-10-27) - Versionsnummer i scriptets og resultatfilernes navne. Nye lag i
                      GeoPackage-filen: matrikel (skel), centrum (rødt punkt), natur
                      (træer som cirkler og krat, der hver for sig eller sammen er >=
                      100 m²; erstatter traedaekke), naturorienteret (tomt lag til
                      indtegning; ved genberegning flyttes indtegnet græs fra Grønt til
                      Natur) og beskyttet_natur (§3-naturtyper, §3-vandløb, Natura 2000
                      og fredninger inden for 1 km fra Miljøportalen, med afstand til
                      skellet; fjernet igen i v5.6). Træer tæller kun, når toppen står på matriklen. To mål:
                      trædække (dækket areal) og samlet kroneareal (summen). Signatur-
                      forklaringen viser kun klassenavne. Ortofotoets årgang i log og
                      Excel. Nyt Excel-ark: Beskyttet natur 1 km.
  v5.4 (2026-10-26) - Vedplanteregler rullet tilbage til v5.2 (v5.3's regler for
                      sammenhæng, enkeltstående træer og automatiske bede fjernet; bede
                      lægges selv i klassen). Excel fra v5.3 beholdt. Farver harmoniseret
                      med lagkagediagrammet: bebygget mørkegrå, befæstet lysegrå, grønt
                      lysegrøn, natur mørkegrøn; diagrammet får de samme farver.
                      Trædække: hvert træ vises som en cirkel om sin top (toppe fundet i
                      højdemodellen, trægrupper delt mellem toppene); trædækkets areal er
                      det samlede dækkede areal inden for matriklen.
  v5.3 (2026-10-25) - Vedplanter: stykker under samle_afstand_m (3 m) fra hinanden måles
                      som én flade; brede flader >= 100 m² er krat og trægrupper (også
                      smalle stumper, der hænger ved); overvejende smalle flader er hæk.
                      Enkeltstående træer (store træer, bytræer) skal være runde OG stå
                      alene (ingen andre vedplanter inden for ensom_afstand_m). Bede findes
                      automatisk: bar jord med regelmæssig form, 2-100 m² (i "Hæk, bede og
                      bytræer"). Excel: fire kategorier Bebygget, Befæstet, Grønt og Natur
                      (store træer, krat og trægrupper, vand og ekstensiv græs) med formler,
                      indtastningsfelt til ekstensiv græs og lagkagediagram.
  v5.2 (2026-10-24) - Kroner: sammenhængende vedplanter over krone_min_hoejde (1,5 m)
                      med en top >= trae_min_hoejde (3 m); gælder både arealdaekke og
                      traedaekke. Runde kroner (areal / mindste omsluttende cirkel >=
                      rundhed_min, 0,55) er enkeltstående træer: "Store træer" (>= 100
                      m², naturelement) eller bytræer (under 100 m², i "Hæk, bede og
                      bytræer"); den lave kant under 1,5 m om dem lægges til fladen.
                      Uregelmæssige vedplanteflader >= 100 m² er "Krat og trægrupper"
                      (naturelement). Kronens form og størrelse måles på hele kronen,
                      også uden for skellet (buffer 15 m). Excel viser antal store træer
                      og bytræer. Filer fra v5.0 og v5.1 genberegnes med deres klasser.
  v5.1 (2026-10-23) - Vedplanter opdelt funktionelt: Træer og Krat som naturelementer
                      (bred, sammenhængende vedplanteflade >= natur_min_areal, 100 m²;
                      træer >= 3 m, krat 0,5-3 m) og "Hæk, bede og bytræer" (smallere
                      end 3 m eller mindre end 100 m²). Mindste flade for befæstet sænket
                      til 9 m² (små befæstede flader bevares). Genberegning opdaterer
                      også arealerne i signaturforklaringen i GeoPackage-filen. Filer fra
                      v5.0 genberegnes med v5.0's klasser.
  v5.0 (2026-10-22) - Forenklet udgave til arealfordeling. Ét lag "arealdaekke" med
                      seks klasser (bygning, befæstet, græs, hæk og krat, træer, vand)
                      set ovenfra, og et separat lag "traedaekke" (alle trækroner over
                      3 m, også over befæstet). Færre og større polygoner (mindste flade
                      25 m²). Feltet "kode" har rulleliste i QGIS, og "klasse" og
                      "areal_m2" opdateres selv ved redigering. Excel med arkene
                      Arealfordeling, Klasser og Om opgørelsen, beregnet fra polygonerne.
                      Ny funktion: genberegn Excel fra en rettet GeoPackage-fil.
                      Fjernet: lag 2, bede, langt græs, "andet" og CSV-filer.
                      Bevaret fra v4.x: BFE-søgning, kalibrerede tærskler, bindinger mod
                      biler, tagkanter og skygge, jord under biler, rund udglatning,
                      rensning af småpletter, vand fra GeoDanmark, farver i GeoPackage.
  v4.5 (2026-10-22) - Bygning som egen klasse i lag 1. (Se v4.5-filen for v1.0-v4.5.)

HVAD SCRIPTET GØR
  Hver 0,4 x 0,4 m celle får én klasse, som man ser arealet oppefra:

    1  Bygning      GeoDanmark-bygningspolygoner
    6  Vand         GeoDanmark-søer
    Krone = sammenhængende vedplanter over KRONE_MIN_HOEJDE med en top >= TRAE_MIN_HOEJDE.
    Rund krone = areal / mindste omsluttende cirkel >= RUNDHED_MIN (enkeltstående træ).
    8  Store træer  træ med top på matriklen og kronecirkel >= NATUR_MIN_AREAL
                    (naturelement); vises som cirkel (se NATUR-laget nedenfor)
    3  Krat og      uregelmæssige vedplanteflader (træer og/eller krat), brede (>=
       trægrupper   HAEK_MAX_BREDDE) og >= NATUR_MIN_AREAL (naturelement)
    7  Hæk, bede    runde kroner under NATUR_MIN_AREAL (bytræer), vedplanter smallere end
       og bytræer   HAEK_MAX_BREDDE (hække, trærækker) og øvrige vedplanteflader under
                    NATUR_MIN_AREAL (busketter). Bede lægges selv i klassen i QGIS.
    Den lave kant (under KRONE_MIN_HOEJDE) om enkeltstående træer lægges til fladen.
    Kronens form og størrelse måles på hele kronen, også uden for skellet.
    4  Græs         NDVI >= NDVI_VEG_MIN, eller slidt græs/bar jord (NDVI >=
                    BARJORD_NDVI_MIN og rødlighed >= BARJORD_ROEDHED_MIN)
    5  Befæstet     resten (asfalt, beton, fliser, gråt grus)

  Bindinger for vedplanter: NDVI >= VED_NDVI_MIN; ingen inden for BYGNING_BUFFER_M af
  bygninger (tagkanter); inden for BYGNING_NAER_M af bygninger (skygge) og for lave
  objekter, der mest er omgivet af befæstet (bilrækker), kræves NDVI >=
  VED_NDVI_SIKKER og NIR - rød >= VED_NIR_OVERSKUD_MIN; lave objekter under
  BIL_MAX_AREAL på befæstet fjernes altid. Jorden under biler og andre hævede objekter,
  der ikke er vedplanter, får klasse efter nærmeste synlige jord.

  Kortet glattes (rund udglatning) og renses for flader under MMU_M2 (befæstet:
  MMU_BEFAESTET_M2; hæk, bede og bytræer: MMU_HAEK_M2), som lægges til den mest
  udbredte naboklasse. Bygninger og søer følger
  altid GeoDanmark.

  NATUR-laget viser træer (som cirkler) og krat, der hver for sig eller sammen udgør
  mindst NATUR_MIN_AREAL. Kun træer, hvis top står på matriklen, tæller med.
  Trædække (dækket areal, overlap én gang) og samlet kroneareal (summen af kronerne)
  beregnes af alle træer med top på matriklen. Træerne findes sådan: toppe (lokale maksima >=
  TRAE_MIN_HOEJDE, mindst TRAETOP_MIN_AFSTAND_M fra hinanden) findes i højdemodellen,
  kronerne (som ovenfor, også over befæstet, uden smalle hække) deles mellem toppene
  (nærmeste top inden for samme krone), og hvert træ bliver
  en cirkel om toppen med samme areal som dets kronedel (huller fyldt ud) gange
  KRONE_RADIUS_FAKTOR. Trædækkets areal er det samlede dækkede areal inden for
  matriklen (overlap tælles én gang). Det er en selvstændig metrik og
  lægges ikke sammen med arealfordelingen.

  EXCEL (<id>_arealer.xlsx), beregnet fra polygonerne:
    Arealfordeling   Bebygget, Befæstet, Grønt (græs + hæk, bede og bytræer) og Natur
                     (store træer + krat og trægrupper + vand + ekstensiv græs), med
                     indtastningsfelt til ekstensiv græs, formler og lagkagediagram;
                     Trædække for sig
    Klasser          de syv klasser, Naturelementer i alt og Trækroner over befæstet
    Om opgørelsen    version, dato, arealer, matrikler, parametre og kildeangivelse

  GENBEREGNING: Retter du polygoner i QGIS (feltet kode), laver
    python arealdaekke.py --genberegn FIL.gpkg
  (eller valg "g" i startfilen) den samme Excel ud fra den rettede fil og opdaterer
  arealerne i signaturforklaringen (genindlæs laget i QGIS bagefter).

DATAKILDER (Datafordeleren, kræver gratis API-nøgle fra portal.datafordeler.dk)
  Matriklen2 WFS, GeoDanmark WFS, DHM WCS, GeoDanmark Ortofoto forår WMS.
  Kildeangivelse: "Indeholder data fra Klimadatastyrelsen (Matriklen, GeoDanmark,
  Danmarks Højdemodel, GeoDanmark Ortofoto)" + årstal.

INSTALLATION
  pip install requests numpy pandas geopandas pyogrio rasterio scipy pillow openpyxl

BRUG
  Nemmest: dobbeltklik på koer_arealdaekke.bat og vælg i menuen.
  Mange ejendomme: koer_matrikelliste.bat (læser matrikelliste.csv).
  Kommandolinje:
    python arealdaekke.py --bfe 1234567 --ud resultater --gem-mellemlag
    python arealdaekke.py --matrikelliste matrikelliste.csv --ud resultater
    python arealdaekke.py --genberegn resultater\\VKR1_arealdaekke.gpkg
    python arealdaekke.py --test-forbindelse

OUTPUT (pr. ejendom i mappen --ud\\<id>; <id>_v5_8 = ejendommens navn og scriptets version)
  <id>_v5_9_arealer.xlsx      Excel: Arealfordeling, Klasser, Om opgørelsen
  <id>_v5_9_arealdaekke.gpkg  lagene arealdaekke, natur, naturorienteret, matrikel og
                              centrum med farver
  <id>_v5_9_arealdaekke.tif   rasterudgave af arealdaekke (kalibreringsværktøjet)
  <id>_v5_9_log.json          parametre, lagnavne, tidspunkt og kildeangivelse
  Beskyttet natur i nærheden findes med QGIS-værktøjet beskyttet_natur_vX_Y.py.
  Med --gem-mellemlag også nDSM, NDVI og farvesignaler som GeoTIFF (til kalibrering).

KENDTE BEGRÆNSNINGER
  - Forårsfotoet er optaget før løvspring. Eng og uslået græs i vinterdvale kan blive
    befæstet; ret dem i QGIS og genberegn.
  - Gråt grus kan ikke skilles fra belægning og bliver befæstet.
  - Træer over befæstet tæller som træer (grønt), som man ser arealet oppefra.
  - Højdemodel og ortofoto er fra forskellige år.
"""

import argparse
import datetime as dt
import io
import json
import math
import os
import sys
import time
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
import requests
from PIL import Image
from rasterio.features import rasterize, shapes
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from rasterio.warp import reproject, Resampling
from scipy import ndimage
from shapely.geometry import shape
from shapely.ops import unary_union

VERSION = "5.9"
CRS = "EPSG:25832"
CRS_URN = "urn:ogc:def:crs:EPSG::25832"

# =============================================================================
# PARAMETRE - ret her. Alle værdier skrives i loggen og i Excel, så kørsler kan genskabes.
# =============================================================================
P = {
    "oploesning_m": 0.4,          # celle-størrelse (DHM's oprindelige opløsning)
    "buffer_m": 15.0,             # buffer om arealet (kroner måles også uden for skellet)
    # Jord: græs mod befæstet (kalibreret på BFE 7594474, v1.6)
    "ndvi_veg_min": 0.10,         # NDVI-grænse for græs
    "barjord_ndvi_min": 0.01,     # slidt græs/bar jord svagt positiv; asfalt negativ
    "barjord_roedhed_min": -0.03, # (R - B) / (R + B); jord brunlig, asfalt grå-blålig
    # Vedplanter
    "trae_min_hoejde": 3.0,       # et træ har en top mindst så høj (m)
    "krone_min_hoejde": 1.5,      # kronen er den sammenhængende vedplante over dette (m)
    "rundhed_min": 0.55,          # areal / mindste omsluttende cirkel; rund = enkelt træ
    "traetop_min_afstand_m": 3.0, # to træers toppe ligger mindst så langt fra hinanden
    "krone_radius_faktor": 1.0,   # cirklens radius gange dette (1,0 = samme areal som kronen)
    "krone_luk_m": 1.0,           # huller mellem grenene i bladløse kroner lukkes op til dette
    "krat_min_hoejde": 0.5,       # hæk og krat er mindst så høje (m)
    "haek_max_bredde": 3.0,       # vedplanter smallere end dette = hæk, bede og bytræer (m)
    "natur_min_areal": 100.0,     # krone eller vedplanteflade >= dette = naturelement
    "ved_ndvi_min": 0.05,         # vedplanter skal have mindst denne NDVI
    "ved_ndvi_sikker": 0.15,      # NDVI krævet nær bygninger og for lave objekter på befæstet
    "ved_nir_overskud_min": 25,   # og NIR - rød (0-255) mindst dette (skygge, biler)
    "bygning_buffer_m": 1.0,      # ingen vedplanter så tæt på bygninger (tagkanter)
    "bygning_naer_m": 3.0,        # inden for dette kræves tydeligt grønt (skygge)
    "bil_max_areal": 25.0,        # lave objekter under dette på befæstet fjernes altid (m²)
    "bil_ring_befaestet": 0.7,    # objekt "står på befæstet", når denne andel af kanten er det
    # Polygoner og rensning
    "mmu_m2": 25.0,               # mindste flade i arealdaekke; mindre lægges til naboen
    "mmu_befaestet_m2": 9.0,      # mindste flade for befæstet (små terrasser, fliser)
    "mmu_haek_m2": 10.0,          # mindste flade for hæk, bede og bytræer
    "mmu_trae_m2": 5.0,           # mindste trækrone i traedaekke
    "udglatning_jord_px": 5,      # rund udglatning af jordklasser (celler; 5 = ca. 2 m)
    "udglatning_ved_px": 3,       # rund udglatning af vedplanter (celler; 3 = ca. 1,2 m)
    "polygon_udglatning_m": 0.5,  # forenkling af polygonkanter (m); 0 = fra
    # Øvrigt
    "exg_veg_min": 0.05,          # bruges kun hvis CIR mangler (RGB-fallback)
    "krat_exg_min": 0.0,          # bruges kun hvis CIR mangler (RGB-fallback)
    "ndsm_medianfilter": 3,       # medianfilter (celler) mod støj i nDSM; 0 = fra
    "max_px_pr_flise": 2000,      # store arealer hentes i fliser af denne størrelse
    "wfs_antal_pr_side": 1000,
    "timeout_s": 120,
}

URL = {
    "matrikel_wfs": "https://wfs.datafordeler.dk/MATRIKLEN2/MatGaeldendeOgForeloebigWFS/1.0.0/WFS",
    "geodanmark_wfs": "https://wfs.datafordeler.dk/GEODKV/GEODKV_WFS/1.0.0/WFS",
    "dhm_wcs": "https://wcs.datafordeler.dk/DHMNedboer/dhm_wcs/1.0.0/WCS",
    "orto_wms": "https://wms.datafordeler.dk/GeoDanmarkOrto/orto_foraar/1.0.0/WMS",
}

# Lagnavne. None = find automatisk via GetCapabilities. Kør --test-forbindelse
# og ret her, hvis Datafordeleren har ændret navne.
LAG = {
    "matrikel": "mat:Jordstykke_Gaeldende",
    "matrikel_felt_ejerlav": "ejerlavskode",
    "matrikel_felt_nr": "matrikelnummer",
    "matrikel_felt_bfe": "samletFastEjendomLokalId",
    "bygning": "geodkv_v001:bygning_current",   # None = find automatisk
    "soe": None,              # automatisk: lag med "soe" i navnet (GeoDanmark sø)
    "dtm": "dhm_terraen",
    "dsm": "dhm_overflade",
    "orto_cir": "orto_foraar_cir",  # nyeste årgang; fx "geodanmark_2025_12_5cm_cir"
                                    # låser et bestemt år (til monitering over tid)
    "orto_rgb": "orto_foraar",
}

KLASSER = {1: "Bygning", 5: "Befæstet", 4: "Græs", 8: "Store træer (naturelement)",
           3: "Krat og trægrupper (naturelement)", 7: "Hæk, bede og bytræer", 6: "Vand"}
KLASSER_V51 = {1: "Bygning", 5: "Befæstet", 4: "Græs", 2: "Træer (naturelement)",
               3: "Krat (naturelement)", 7: "Hæk, bede og bytræer", 6: "Vand"}
KLASSER_V50 = {1: "Bygning", 5: "Befæstet", 4: "Græs", 3: "Hæk og krat", 2: "Træer",
               6: "Vand"}      # til genberegning af filer fra v5.0
KLASSE_FARVER = {   # RGB; ret her for at ændre farverne (harmoniseret med lagkagediagrammet)
    1: (118, 113, 113),   # Bygning: mørkegrå (Bebygget)
    5: (174, 170, 170),   # Befæstet: lysegrå (Befæstet)
    4: (197, 224, 180),   # Græs: lysegrøn (Grønt)
    7: (150, 196, 120),   # Hæk, bede og bytræer: lidt mørkere grøn (Grønt)
    8: (40, 80, 30),      # Store træer: mørkegrøn (Natur)
    2: (40, 80, 30),      # (Træer i v5.1-filer)
    3: (70, 115, 45),     # Krat og trægrupper: mørkegrøn, lidt lysere (Natur)
    6: (74, 144, 217),    # Vand: blå i kortet (Natur i lagkagen)
}
KATEGORI_FARVER = {"Bebygget": (118, 113, 113), "Befæstet": (174, 170, 170),
                   "Grønt": (197, 224, 180), "Natur": (40, 80, 30)}
TRAEDAEKKE_NAVN = {2: "Trædække"}
GRUPPER = [("Bebygget", (1,)), ("Befæstet", (5,)), ("Grønt", (4, 7)), ("Natur", (8, 3, 6))]
GRUPPER_V51 = [("Bebygget", (1,)), ("Befæstet", (5,)), ("Grønt", (4, 7)), ("Natur", (2, 3, 6))]
GRUPPER_V50 = [("Bebygget", (1,)), ("Befæstet", (5,)), ("Grønt", (4, 3)), ("Natur", (2, 6))]
NATUR_KODER = (8, 2, 3)
LAASTE_KODER = (1, 6)        # følger altid GeoDanmark
# Manuelle klasser fra ældre kalibreringspunkter omsættes (v1-v4.5)
GAMLE_KODER = {11: 4, 12: 5, 14: 1, 13: 4, 8: 4, 7: 0, 9: 0, 10: 0}


def klasse_navne(p=None):
    return dict(KLASSER)


# =============================================================================
# DATAFORDELEREN
# =============================================================================
def _lokal(tag):
    return tag.rsplit("}", 1)[-1]


def _tjek_ogc_fejl(r):
    """Datafordeleren kan svare HTTP 200 med en XML-fejl. Fang den."""
    start = r.content[:600].lower()
    if b"exceptionreport" in start or b"serviceexception" in start:
        raise RuntimeError("OGC-fejl: " + r.text[:500])


class Datafordeler:
    def __init__(self, apikey, timeout):
        if not apikey:
            sys.exit("Mangler API-nøgle. Sæt miljøvariablen DATAFORDELER_APIKEY "
                     "eller brug --apikey.")
        self.apikey = apikey
        self.timeout = timeout
        self.s = requests.Session()
        self._caps = {}

    def get(self, url, params):
        p = dict(params)
        p["apikey"] = self.apikey
        fejl = None
        for forsoeg in range(3):
            try:
                r = self.s.get(url, params=p, timeout=self.timeout)
            except requests.RequestException as e:
                fejl = type(e).__name__
                time.sleep(2 * (forsoeg + 1))
                continue
            if r.status_code == 200:
                return r
            if r.status_code in (429, 500, 502, 503, 504):
                fejl = f"HTTP {r.status_code}"
                time.sleep(2 * (forsoeg + 1))
                continue
            # URL med API-nøgle udskrives bevidst ikke
            raise RuntimeError(f"HTTP {r.status_code} fra {url}: {r.text[:300]}")
        raise RuntimeError(f"Intet brugbart svar fra {url} ({fejl})")

    def lagnavne(self, url, service):
        if url in self._caps:
            return self._caps[url]
        version = {"WFS": "2.0.0", "WMS": "1.3.0", "WCS": "1.0.0"}[service]
        r = self.get(url, {"SERVICE": service, "REQUEST": "GetCapabilities",
                           "VERSION": version})
        _tjek_ogc_fejl(r)
        parent, child = {"WFS": ("FeatureType", "Name"), "WMS": ("Layer", "Name"),
                         "WCS": ("CoverageOfferingBrief", "name")}[service]
        navne = []
        for el in ET.fromstring(r.content).iter():
            if _lokal(el.tag) == parent:
                for c in el:
                    if _lokal(c.tag) == child and c.text:
                        navne.append(c.text.strip())
        self._caps[url] = navne
        return navne

    def wfs_hent(self, url, typename, bbox=None, filter_xml=None):
        n = P["wfs_antal_pr_side"]
        dele, start = [], 0
        while True:
            params = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature",
                      "TYPENAMES": typename, "SRSNAME": CRS_URN,
                      "COUNT": n, "STARTINDEX": start}
            if bbox is not None:
                params["BBOX"] = ",".join(f"{v:.3f}" for v in bbox) + "," + CRS_URN
            if filter_xml is not None:
                params["FILTER"] = filter_xml
            r, sidste_fejl = None, None
            for fmt in ("application/json", None):   # GeoJSON først, ellers GML
                pp = dict(params)
                if fmt:
                    pp["OUTPUTFORMAT"] = fmt
                try:
                    r = self.get(url, pp)
                    _tjek_ogc_fejl(r)
                    break
                except RuntimeError as e:
                    sidste_fejl, r = e, None
            if r is None:
                raise sidste_fejl
            gdf = _laes_vektor(r.content)
            if gdf.empty:
                break
            dele.append(gdf)
            if len(gdf) < n or start > 500_000:
                break
            start += n
        if not dele:
            return gpd.GeoDataFrame(geometry=[], crs=CRS)
        return gpd.GeoDataFrame(pd.concat(dele, ignore_index=True), crs=CRS)


def _laes_vektor(indhold):
    try:
        gdf = gpd.read_file(io.BytesIO(indhold))
    except Exception:
        return gpd.GeoDataFrame(geometry=[], crs=CRS)
    if gdf.empty:
        return gpd.GeoDataFrame(geometry=[], crs=CRS)
    # GeoJSON uden CRS antages at være WGS84 - men her er koordinaterne UTM32
    if gdf.crs is None or (gdf.crs.to_epsg() == 4326 and gdf.total_bounds[2] > 180):
        gdf = gdf.set_crs(CRS, allow_override=True)
    return gdf.to_crs(CRS)


def find_lag(navne, soegeord, foretraek=("current", "gaeldende")):
    kandidater = [n for n in navne if soegeord in n.lower()]
    if not kandidater:
        return None
    for f in foretraek:
        valgt = [n for n in kandidater if f in n.lower()]
        if valgt:
            return sorted(valgt)[-1]
    return sorted(kandidater)[-1]   # sidst i sortering = typisk nyeste årgang


def _filter(betingelser):
    """betingelser: [(felt, værdi, skelnes_store_små_bogstaver), ...] - alle skal gælde."""
    dele = "".join(
        f'<fes:PropertyIsEqualTo{"" if case else " matchCase=\"false\""}>'
        f'<fes:ValueReference>{felt}</fes:ValueReference>'
        f'<fes:Literal>{escape(str(vaerdi))}</fes:Literal></fes:PropertyIsEqualTo>'
        for felt, vaerdi, case in betingelser)
    if len(betingelser) > 1:
        dele = f"<fes:And>{dele}</fes:And>"
    return f'<fes:Filter xmlns:fes="http://www.opengis.net/fes/2.0">{dele}</fes:Filter>'


def hent_matrikel(df, ejerlav, matrikelnr):
    filt = _filter([(LAG["matrikel_felt_ejerlav"], ejerlav, True),
                    (LAG["matrikel_felt_nr"], matrikelnr, False)])
    gdf = df.wfs_hent(URL["matrikel_wfs"], LAG["matrikel"], filter_xml=filt)
    if gdf.empty:
        raise RuntimeError(f"Matrikel {matrikelnr}, ejerlav {ejerlav} blev ikke fundet. "
                           "Tjek ejerlavskoden (tallet, ikke navnet).")
    return gdf


def hent_bfe(df, bfe):
    """Alle jordstykker (matrikler), der hører til ejendommen med BFE-nummeret."""
    filt = _filter([(LAG["matrikel_felt_bfe"], bfe, True)])
    gdf = df.wfs_hent(URL["matrikel_wfs"], LAG["matrikel"], filter_xml=filt)
    if gdf.empty:
        raise RuntimeError(f"BFE-nummer {bfe} blev ikke fundet. Tjek nummeret på OIS.dk.")
    return gdf


def registreret_areal(gdf):
    for kol in gdf.columns:
        if "registreretareal" in kol.lower().replace("_", ""):
            vals = pd.to_numeric(gdf[kol], errors="coerce")
            if vals.notna().any():
                return float(vals.sum())
    return None


# =============================================================================
# RASTERHENTNING
# =============================================================================
def lav_grid(bounds, res, buffer):
    minx = math.floor((bounds[0] - buffer) / res) * res
    miny = math.floor((bounds[1] - buffer) / res) * res
    maxx = math.ceil((bounds[2] + buffer) / res) * res
    maxy = math.ceil((bounds[3] + buffer) / res) * res
    bredde = int(round((maxx - minx) / res))
    hoejde = int(round((maxy - miny) / res))
    return from_origin(minx, maxy, res, res), bredde, hoejde, (minx, miny, maxx, maxy)


def _fliser(bredde, hoejde, maxpx):
    for r0 in range(0, hoejde, maxpx):
        for c0 in range(0, bredde, maxpx):
            yield r0, c0, min(maxpx, hoejde - r0), min(maxpx, bredde - c0)


def _flise_bbox(transform, r0, c0, h, w):
    res = transform.a
    minx = transform.c + c0 * res
    maxy = transform.f - r0 * res
    return minx, maxy - h * res, minx + w * res, maxy


def hent_wcs(df, coverage, transform, bredde, hoejde):
    ud = np.full((hoejde, bredde), np.nan, dtype=np.float32)
    res = transform.a
    for r0, c0, h, w in _fliser(bredde, hoejde, P["max_px_pr_flise"]):
        bb = _flise_bbox(transform, r0, c0, h, w)
        r = df.get(URL["dhm_wcs"], {
            "SERVICE": "WCS", "VERSION": "1.0.0", "REQUEST": "GetCoverage",
            "COVERAGE": coverage, "CRS": CRS, "RESPONSE_CRS": CRS,
            "BBOX": ",".join(f"{v:.3f}" for v in bb),
            "WIDTH": w, "HEIGHT": h, "FORMAT": "GTiff"})
        _tjek_ogc_fejl(r)
        flise = np.full((h, w), np.nan, dtype=np.float32)
        with MemoryFile(r.content) as mf, mf.open() as src:
            reproject(source=src.read(1).astype(np.float32),
                      src_transform=src.transform, src_crs=src.crs or CRS,
                      src_nodata=src.nodata, destination=flise,
                      dst_transform=from_origin(bb[0], bb[3], res, res), dst_crs=CRS,
                      dst_nodata=np.nan, resampling=Resampling.bilinear)
        ud[r0:r0 + h, c0:c0 + w] = flise
    return ud


def hent_wms(df, lag, transform, bredde, hoejde):
    ud = np.zeros((3, hoejde, bredde), dtype=np.uint8)
    for r0, c0, h, w in _fliser(bredde, hoejde, P["max_px_pr_flise"]):
        bb = _flise_bbox(transform, r0, c0, h, w)
        r = df.get(URL["orto_wms"], {
            "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
            "LAYERS": lag, "STYLES": "", "CRS": CRS,
            "BBOX": ",".join(f"{v:.3f}" for v in bb),
            "WIDTH": w, "HEIGHT": h, "FORMAT": "image/png"})
        if "image" not in r.headers.get("Content-Type", ""):
            raise RuntimeError("WMS svarede ikke med et billede: " + r.text[:300])
        img = Image.open(io.BytesIO(r.content)).convert("RGB")
        if img.size != (w, h):
            raise RuntimeError(f"WMS returnerede {img.size}, forventede {(w, h)}. "
                               "Sænk max_px_pr_flise.")
        ud[:, r0:r0 + h, c0:c0 + w] = np.asarray(img).transpose(2, 0, 1)
    return ud


# =============================================================================
# SIGNALER
# =============================================================================
def ndvi_fra_cir(cir):
    """CIR-billede: bånd 1 = NIR, bånd 2 = rød, bånd 3 = grøn."""
    nir, roed = cir[0].astype(np.float32), cir[1].astype(np.float32)
    return (nir - roed) / np.maximum(nir + roed, 1.0)


def exg_fra_rgb(rgb):
    """Excess green på normaliserede farvekoordinater: 2g - r - b."""
    a = rgb.astype(np.float32)
    s = np.maximum(a.sum(axis=0), 1.0)
    r, g, b = a[0] / s, a[1] / s, a[2] / s
    return 2 * g - r - b


def roedhed_fra_rgb(rgb):
    """(R - B) / (R + B): brunlig jord er positiv, grå asfalt og beton omkring 0."""
    r, b = rgb[0].astype(np.float32), rgb[2].astype(np.float32)
    return (r - b) / np.maximum(r + b, 1.0)


def gulhed_fra_rgb(rgb):
    """(R + G - 2B) / (R + G + 2B): halmgule, visne strå er positive."""
    a = rgb.astype(np.float32)
    return (a[0] + a[1] - 2 * a[2]) / np.maximum(a[0] + a[1] + 2 * a[2], 1.0)


def roed_groen_fra_rgb(rgb):
    """(R - G) / (R + G): visne strå og jord er positive, grønt græs negativt."""
    a = rgb.astype(np.float32)
    return (a[0] - a[1]) / np.maximum(a[0] + a[1], 1.0)


def tekstur_fra(baand, stoerrelse=5):
    """Lokal standardafvigelse (0-1-skala) i et vindue: langt græs er uroligt."""
    x = baand.astype(np.float32) / 255.0
    m1 = ndimage.uniform_filter(x, stoerrelse)
    m2 = ndimage.uniform_filter(x * x, stoerrelse)
    return np.sqrt(np.maximum(m2 - m1 * m1, 0))


def otsu_taerskel(v, bins=256):
    v = v[np.isfinite(v)]
    if v.size < 100:
        return None
    hist, kanter = np.histogram(v, bins=bins)
    c = (kanter[:-1] + kanter[1:]) / 2
    w0 = np.cumsum(hist)
    w1 = w0[-1] - w0
    s0 = np.cumsum(hist * c)
    with np.errstate(divide="ignore", invalid="ignore"):
        m0 = s0 / w0
        m1 = (s0[-1] - s0) / w1
        mellem = w0 * w1 * (m0 - m1) ** 2
    return float(c[np.nanargmax(mellem)])


# =============================================================================
# KLASSIFIKATION
# =============================================================================
def _cirkel(radius_px):
    rr = int(np.ceil(radius_px))
    y, x = np.ogrid[-rr:rr + 1, -rr:rr + 1]
    return (x * x + y * y) <= radius_px * radius_px


def jordsignatur(vi, vi_veg_min, roedhed, p):
    if roedhed is None:
        return np.zeros(vi.shape, dtype=bool)
    jord = ((vi >= p["barjord_ndvi_min"]) & (roedhed >= p["barjord_roedhed_min"])
            ).astype(np.float32)
    return (ndimage.uniform_filter(jord, size=3) > 0.5) & (vi < vi_veg_min)


def klassificer_jord(byg_maske, vand_maske, vi, vi_veg_min, roedhed, p):
    """Jordoverfladen: 1 bygning, 6 vand, 4 græs (grønt eller jordsignatur), 5 befæstet."""
    f = np.full(vi.shape, 5, dtype=np.uint8)
    f[(vi >= vi_veg_min) | jordsignatur(vi, vi_veg_min, roedhed, p)] = 4
    f[vand_maske] = 6
    f[byg_maske] = 1
    return f


def find_strukturer(ndsm, vi, ved_vi_min, byg_maske, flader, p, nir_overskud=None):
    """Vedplanter med bindinger. Returnerer (klasser, trae): klasser er 0 (ingen),
    2 (>= trae_min_hoejde) og 3 (lavere); trae er alle vedplanter >= trae_min_hoejde."""
    res = p["oploesning_m"]
    h = np.nan_to_num(ndsm, nan=0.0)
    buffer = ndimage.binary_dilation(byg_maske, structure=_cirkel(p["bygning_buffer_m"] / res))
    naer = ndimage.binary_dilation(byg_maske, structure=_cirkel(p["bygning_naer_m"] / res))
    tydeligt_groen = vi >= p["ved_ndvi_sikker"]
    if nir_overskud is not None:
        tydeligt_groen &= nir_overskud >= p["ved_nir_overskud_min"]
    ved = ((h >= p["krat_min_hoejde"]) & (vi >= ved_vi_min) & ~buffer & (flader != 6)
           & (tydeligt_groen | ~naer))
    # Lave objekter, der mest er omgivet af befæstet (biler, containere)
    lab, n = ndimage.label(ved, structure=np.ones((3, 3)))
    if n:
        otte = np.ones((3, 3), dtype=bool)
        stoerrelse = np.bincount(lab.ravel())[1:] * res * res
        maxh = ndimage.maximum(h, lab, index=np.arange(1, n + 1))
        kandidater = np.flatnonzero(maxh < p["trae_min_hoejde"]) + 1
        udsnit = ndimage.find_objects(lab)
        for cid in kandidater:
            sl = udsnit[cid - 1]
            r0, r1 = max(sl[0].start - 1, 0), min(sl[0].stop + 1, lab.shape[0])
            c0, c1 = max(sl[1].start - 1, 0), min(sl[1].stop + 1, lab.shape[1])
            obj = lab[r0:r1, c0:c1] == cid
            ring = ndimage.binary_dilation(obj, structure=otte) & ~obj
            omkring = flader[r0:r1, c0:c1][ring]
            andel_bef = np.mean(omkring == 5) if omkring.size else 0.0
            fjern = stoerrelse[cid - 1] < p["bil_max_areal"] and andel_bef >= 0.5
            if not fjern and andel_bef >= p["bil_ring_befaestet"]:
                fjern = np.median(tydeligt_groen[r0:r1, c0:c1][obj]) < 0.5
            if fjern:
                ved[r0:r1, c0:c1][obj] = False
    trae = ved & (h >= p["trae_min_hoejde"])          # til trædække (også smalle rækker)
    s_ = np.zeros(h.shape, dtype=np.uint8)
    s_[trae] = 2
    s_[ved & (h < p["trae_min_hoejde"])] = 3
    return s_, trae


def fyld_under_kroner(flader, daekket, areal_maske):
    """Jorden under vedplanter og andre hævede objekter (biler, containere) får
    klasse efter nærmeste synlige jord."""
    kilde = np.isin(flader, (4, 5, 6, 8)) & ~daekket & areal_maske
    under = daekket & areal_maske & (flader != 1)
    if not kilde.any() or not under.any():
        return flader
    _, (ri, ci) = ndimage.distance_transform_edt(~kilde, return_indices=True)
    ud = flader.copy()
    ud[under] = flader[ri[under], ci[under]]
    return ud


def _rundhed(rr, cc):
    """Areal / mindste omsluttende cirkel for en krone (pixelkoordinater)."""
    import shapely
    from shapely.geometry import MultiPoint
    if rr.size < 5:
        return 1.0
    hjoerner = np.concatenate([np.column_stack([cc + dx, rr + dy])
                               for dx in (0, 1) for dy in (0, 1)])
    radius = shapely.minimum_bounding_radius(MultiPoint(hjoerner).convex_hull)
    return float(rr.size / (np.pi * radius * radius)) if radius > 0 else 1.0


def klassificer_vedplanter(v, ndsm, areal_maske, p):
    """v: 0/2/3 fra find_strukturer. Returnerer (klasser, kroner, antal):
    klasser 0, 8 store træer, 3 krat og trægrupper, 7 hæk, bede og bytræer;
    kroner = alle kroner (til trædække); antal = {"store": n, "by": n} inden for arealet."""
    res = p["oploesning_m"]
    h = np.nan_to_num(ndsm, nan=0.0)
    ved = v > 0
    ud = np.zeros(v.shape, dtype=np.uint8)
    antal = {"store": 0, "by": 0}
    if not ved.any():
        return ud, np.zeros(v.shape, dtype=bool), antal
    otte = np.ones((3, 3), dtype=bool)
    krone_px = ved & (h >= p["krone_min_hoejde"])
    lab, n = ndimage.label(krone_px, structure=otte)
    kroner = np.zeros(v.shape, dtype=bool)
    rund = np.zeros(v.shape, dtype=bool)
    if n:
        top = ndimage.maximum(h, lab, index=np.arange(1, n + 1))
        med_top = np.flatnonzero(top >= p["trae_min_hoejde"]) + 1
        kroner = np.isin(lab, med_top)
        udsnit = ndimage.find_objects(lab)
        for cid in med_top:
            sl = udsnit[cid - 1]
            plet = lab[sl] == cid
            rr, cc = np.nonzero(plet)
            if _rundhed(rr, cc) < p["rundhed_min"]:
                continue
            areal = rr.size * res * res
            kode = 8 if areal >= p["natur_min_areal"] else 7
            ud[sl][plet] = kode
            rund[sl] |= plet
            mr, mc = int(round(rr.mean())) + sl[0].start, int(round(cc.mean())) + sl[1].start
            if areal_maske[mr, mc]:
                antal["store" if kode == 8 else "by"] += 1
    # Lav kant om enkeltstående træer lægges til fladen
    kant = ndimage.binary_dilation(rund, structure=_cirkel(p["krone_min_hoejde"] / res))
    rest = ved & ~rund & ~(kant & (h < p["krone_min_hoejde"]))
    # Øvrige vedplanter: brede flader >= natur_min_areal = krat og trægrupper; ellers 7
    smal = rest & ~ndimage.binary_opening(rest, structure=_cirkel(p["haek_max_bredde"] / 2 / res))
    bred = rest & ~smal
    lab2, n2 = ndimage.label(bred, structure=otte)
    natur = np.zeros(v.shape, dtype=bool)
    if n2:
        stoerrelse = np.bincount(lab2.ravel())[1:] * res * res
        natur = np.isin(lab2, np.flatnonzero(stoerrelse >= p["natur_min_areal"]) + 1)
    ud[rest & natur] = 3
    ud[rest & ~natur] = 7
    return ud, kroner, antal


def traekroner_som_cirkler(kroner, ndsm, transform, p):
    """Én cirkel pr. træ. Smalle dele (hække under haek_max_bredde) fjernes fra kronerne;
    toppe = lokale maksima (mindst traetop_min_afstand_m fra hinanden); hver krone deles
    mellem sine toppe (nærmeste top); cirkel om toppen med samme areal som kronedelens
    ydre (konvekse) omrids gange krone_radius_faktor. Omridset svarer bedre til kronen
    med blade end de celler, laserskanningen før løvspring rammer."""
    from shapely.geometry import Point, MultiPoint
    res = p["oploesning_m"]
    tom = gpd.GeoDataFrame({"kode": [], "hoejde_m": [], "krone_m2": []}, geometry=[], crs=CRS)
    h = np.nan_to_num(ndsm, nan=0.0).astype(np.float32)
    # Bladløse kroner: luk huller mellem grenene, før smalle strukturer (hække) fjernes
    luk = int(round(p["krone_luk_m"] / res))
    kr0 = kroner
    if luk > 0:
        kr0 = ndimage.binary_fill_holes(ndimage.binary_closing(kroner, structure=_cirkel(luk)) | kroner)
    kr = kr0 & ndimage.binary_opening(kr0, structure=_cirkel(p["haek_max_bredde"] / 2 / res))
    if not kr.any():
        return tom
    glat = ndimage.gaussian_filter(np.where(kr, h, 0), 1.0)
    vindue = max(3, int(round(p["traetop_min_afstand_m"] / res)) | 1)
    toppe = (glat >= ndimage.maximum_filter(glat, size=vindue) - 1e-6) & kr & \
            (h >= p["trae_min_hoejde"])
    lab, n = ndimage.label(kr, structure=np.ones((3, 3)))
    rows = []
    for cid, sl in enumerate(ndimage.find_objects(lab), start=1):
        if sl is None:
            continue
        krone = lab[sl] == cid
        tp = toppe[sl] & krone
        tlab, nt = ndimage.label(tp, structure=np.ones((3, 3)))
        if nt == 0:                                        # ingen top fundet: brug højeste punkt
            hk = np.where(krone, h[sl], -1)
            tlab = np.zeros(krone.shape, dtype=np.int32)
            tlab[np.unravel_index(np.argmax(hk), hk.shape)] = 1
            nt = 1
        _, (ri, ci) = ndimage.distance_transform_edt(tlab == 0, return_indices=True)
        tildelt = np.where(krone, tlab[ri, ci], 0)          # nærmeste top inden for kronen
        for tid in range(1, nt + 1):
            del_ = tildelt == tid
            if del_.sum() * res * res < p["mmu_trae_m2"]:
                continue
            rr, cc = np.nonzero(del_)                       # kronens ydre omrids (konveks)
            hj = np.concatenate([np.column_stack([cc + dx, rr + dy])
                                 for dx in (0, 1) for dy in (0, 1)]).astype(float)
            areal = MultiPoint(hj).convex_hull.area * res * res
            pr, pc = np.argwhere(tlab == tid)[0]
            r_, c_ = pr + sl[0].start, pc + sl[1].start
            x = transform.c + (c_ + 0.5) * transform.a
            y = transform.f + (r_ + 0.5) * transform.e
            radius = np.sqrt(areal / np.pi) * p["krone_radius_faktor"]
            rows.append({"kode": 2, "hoejde_m": round(float(h[r_, c_]), 1),
                         "krone_m2": round(float(np.pi * radius ** 2), 1),
                         "geometry": Point(x, y).buffer(radius, 24)})
    return gpd.GeoDataFrame(rows, crs=CRS) if rows else tom


def flertal(k, maske, stoerrelse, med_nul=False, laast=None):
    """Flertalsfilter: hver celle får den klasse, der vejer mest i et rundt (gaussisk)
    vindue omkring den. Celler i
    'laast' (fx bygninger) ændres ikke, og andre klasser kan ikke blive til dem."""
    if stoerrelse < 2:
        return k
    vaerdier = [int(v) for v in np.unique(k[maske]) if med_nul or v > 0]
    if len(vaerdier) < 2:
        return k
    sigma = stoerrelse / 3.0          # rundt (gaussisk) vindue: ingen trappetrin på skrå kanter
    score = np.stack([ndimage.gaussian_filter(((k == v) & maske).astype(np.float32),
                                              sigma=sigma) for v in vaerdier])
    ud = np.array(vaerdier, dtype=np.uint8)[np.argmax(score, axis=0)]
    ud = np.where(maske, ud, 0).astype(np.uint8)
    if laast is not None:
        laast_kode = k[laast & maske]
        ud[laast & maske] = laast_kode
        fejl = ~laast & maske & np.isin(ud, np.unique(laast_kode))
        ud[fejl] = k[fejl]
    return ud


def generaliser(k, maske, p, med_nul=False, mmu=None, laaste=LAASTE_KODER):
    """Lægger sammenhængende pletter under minimumsarealet til den mest udbredte
    naboklasse. mmu: {kode: m²} (standard p["mmu_m2"]). Låste klasser (bygning, vand)
    ændres ikke, og andre pletter lægges ikke til dem, hvis der er andre naboer."""
    res2 = p["oploesning_m"] ** 2
    mmu = mmu or {}
    ud = np.where(maske, k, 0).astype(np.uint8)
    otte = np.ones((3, 3), dtype=bool)
    for _ in range(5):
        aendret = False
        koder = [int(v) for v in np.unique(ud[maske]) if (med_nul or v > 0) and v not in laaste]
        for kode in koder:
            min_px = mmu.get(kode, p["mmu_m2"]) / res2
            lab, n = ndimage.label((ud == kode) & maske, structure=otte)
            if n == 0:
                continue
            stoerrelse = np.bincount(lab.ravel())
            smaa = np.flatnonzero(stoerrelse[1:] < min_px) + 1
            udsnit = ndimage.find_objects(lab)
            for cid in smaa:
                sl = udsnit[cid - 1]
                r0, r1 = max(sl[0].start - 1, 0), min(sl[0].stop + 1, ud.shape[0])
                c0, c1 = max(sl[1].start - 1, 0), min(sl[1].stop + 1, ud.shape[1])
                plet = lab[r0:r1, c0:c1] == cid
                ring = (ndimage.binary_dilation(plet, structure=otte) & ~plet
                        & maske[r0:r1, c0:c1])
                naboer = ud[r0:r1, c0:c1][ring]
                if not med_nul:
                    naboer = naboer[naboer > 0]
                frie = naboer[~np.isin(naboer, laaste)]
                naboer = frie if frie.size else naboer
                if naboer.size:
                    ny = np.bincount(naboer).argmax()
                    if ny != kode:
                        ud[r0:r1, c0:c1][plet] = ny
                        aendret = True
        if not aendret:
            break
    return ud


# =============================================================================
# POLYGONER OG GEOPACKAGE
# =============================================================================
def polygoniser(k, maske, transform, navne, p):
    """Én polygon pr. sammenhængende flade, kanter forenklet som en sammenhængende
    dækning (ingen huller eller overlap mellem naboklasser)."""
    import shapely
    geoms, koder = [], []
    for g, v in shapes(k, mask=maske & (k > 0), transform=transform):
        geoms.append(shape(g))
        koder.append(int(v))
    if not geoms:
        return None
    arr = np.array(geoms, dtype=object)
    tol = p["polygon_udglatning_m"]
    if tol > 0:
        try:
            arr = shapely.coverage_simplify(arr, tol)
        except Exception:   # ældre shapely/GEOS: forenkl hver for sig
            arr = shapely.simplify(arr, tol, preserve_topology=True)
    gdf = gpd.GeoDataFrame({"kode": koder}, geometry=list(arr), crs=CRS)
    gdf = gdf[~gdf.geometry.is_empty].explode(index_parts=False).reset_index(drop=True)
    gdf["klasse"] = gdf["kode"].map(navne)
    gdf["areal_m2"] = gdf.geometry.area.round(1)
    return gdf[["kode", "klasse", "areal_m2", "geometry"]]


def indsaet_vektorflader(pa, geom, lag, erstat_koder=(1, 6), sliver_m2=1.0):
    """Indsætter præcise vektorflader i arealdaekke. lag = [(kode, [geometrier]), ...] i
    prioriteret rækkefølge (den første vinder ved overlap). Rasterpolygoner med koder i
    erstat_koder fjernes og erstattes; de øvrige beskæres. Huller og splinter under
    sliver_m2 gives til den nabo (helst ikke bygning, vand eller store træer), som de deler
    længst grænse med, så laget fortsat dækker matriklen uden huller og overlap."""
    from shapely.ops import unary_union as uu
    laaste = {k for k, _ in lag}
    nye, optaget = [], None
    for kode, geoms in lag:
        dele = [g.intersection(geom) for g in geoms if g is not None and not g.is_empty]
        dele = [d for d in dele if not d.is_empty and d.area > 0]
        if not dele:
            continue
        u = uu(dele)
        if optaget is not None:
            u = u.difference(optaget)
        if u.is_empty:
            continue
        for d in getattr(u, "geoms", [u]):
            if d.geom_type == "Polygon" and d.area > 0:
                nye.append({"kode": kode, "geometry": d})
        optaget = u if optaget is None else optaget.union(u)
    if pa is None or optaget is None:
        return pa
    rest = pa[~pa.kode.isin(erstat_koder)].copy()
    rest["geometry"] = rest.geometry.difference(optaget)
    rest = rest[~rest.geometry.is_empty].explode(index_parts=False)
    rest = rest[rest.geom_type == "Polygon"]
    splinter = rest[rest.geometry.area < sliver_m2]
    rest = rest[rest.geometry.area >= sliver_m2]
    alle = gpd.GeoDataFrame(pd.concat([rest[["kode", "geometry"]],
                                       gpd.GeoDataFrame(nye, crs=CRS)], ignore_index=True),
                            crs=CRS)
    huller = geom.difference(uu(list(alle.geometry)))
    pulje = [h for h in getattr(huller, "geoms", [huller]) if h.geom_type == "Polygon" and h.area > 0]
    pulje += list(splinter.geometry)
    if pulje:
        idx = alle.sindex
        tildel = {}
        for h in pulje:
            hb = h.buffer(0.05)
            kand = [i for i in idx.query(hb, predicate="intersects")]
            if not kand:
                continue
            frie = [i for i in kand if alle.kode.iloc[i] not in laaste] or kand
            bedst = max(frie, key=lambda i: alle.geometry.iloc[i].buffer(0.05).intersection(h.boundary).length)
            tildel.setdefault(bedst, []).append(h)
        for i, hs in tildel.items():
            alle.iloc[i, alle.columns.get_loc("geometry")] = uu([alle.geometry.iloc[i]] + hs)
    alle = alle.explode(index_parts=False).reset_index(drop=True)
    alle = alle[alle.geom_type == "Polygon"]
    alle["klasse"] = alle["kode"].map(KLASSER)
    alle["areal_m2"] = alle.geometry.area.round(1)
    return gpd.GeoDataFrame(alle[["kode", "klasse", "areal_m2", "geometry"]], crs=CRS).reset_index(drop=True)


def _qml_fyld(rgb):
    farve = f"{rgb[0]},{rgb[1]},{rgb[2]},255"
    return (
        '<layer class="SimpleFill" enabled="1" locked="0" pass="0">'
        '<Option type="Map">'
        f'<Option name="color" type="QString" value="{farve}"/>'
        '<Option name="outline_color" type="QString" value="70,70,70,255"/>'
        '<Option name="outline_style" type="QString" value="solid"/>'
        '<Option name="outline_width" type="QString" value="0.1"/>'
        '<Option name="outline_width_unit" type="QString" value="MM"/>'
        '<Option name="style" type="QString" value="solid"/>'
        '</Option>'
        f'<prop k="color" v="{farve}"/><prop k="outline_color" v="70,70,70,255"/>'
        '<prop k="outline_style" v="solid"/><prop k="outline_width" v="0.1"/>'
        '<prop k="outline_width_unit" v="MM"/><prop k="style" v="solid"/>'
        '</layer>')


def qml_stil(koder, navne, rediger=False, klasser_def=None):
    """QGIS-stil: farver pr. klasse (feltet kode). rediger=True giver rulleliste på
    kode, og klasse og areal_m2 opdateres automatisk ved redigering."""
    kat = "".join(f'<category value="{k}" label="{escape(navne[k])}" symbol="{i}" render="true"/>'
                  for i, k in enumerate(koder))
    sym = "".join(f'<symbol type="fill" name="{i}" alpha="0.85" clip_to_extent="1" '
                  f'force_rhr="0">{_qml_fyld(KLASSE_FARVER[k])}</symbol>'
                  for i, k in enumerate(koder))
    felter = ""
    if rediger:
        kd = klasser_def or KLASSER
        liste = "".join(f'<Option type="Map"><Option type="QString" name="{escape(n)}" '
                        f'value="{k}"/></Option>' for k, n in kd.items())
        udtryk = "CASE " + " ".join(f"WHEN \"kode\" = {k} THEN '{n}'"
                                     for k, n in kd.items()) + " END"
        felter = ('<fieldConfiguration><field name="kode" configurationFlags="None">'
                  '<editWidget type="ValueMap"><config><Option type="Map">'
                  f'<Option type="List" name="map">{liste}</Option>'
                  '</Option></config></editWidget></field></fieldConfiguration>'
                  '<defaults>'
                  f'<default field="klasse" expression="{escape(udtryk, {chr(34): "&quot;"})}" applyOnUpdate="1"/>'
                  '<default field="areal_m2" expression="round($area, 1)" applyOnUpdate="1"/>'
                  '</defaults>')
    return ("<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>"
            '<qgis version="3.34" styleCategories="AllStyleCategories">'
            '<renderer-v2 type="categorizedSymbol" attr="kode" symbollevels="0" '
            'enableorderby="0" forceraster="0">'
            f"<categories>{kat}</categories><symbols>{sym}</symbols>"
            f"</renderer-v2>{felter}</qgis>")


def gem_stile_i_gpkg(sti, stile):
    """Gemmer QGIS-stile i GeoPackage-filen (tabellen layer_styles), så lagene
    får farver automatisk, når de åbnes i QGIS."""
    import sqlite3
    con = sqlite3.connect(sti)
    try:
        geomkol = dict(con.execute(
            "SELECT table_name, column_name FROM gpkg_geometry_columns").fetchall())
        con.execute("""CREATE TABLE IF NOT EXISTS layer_styles (
            id INTEGER PRIMARY KEY AUTOINCREMENT, f_table_catalog TEXT(256),
            f_table_schema TEXT(256), f_table_name TEXT(256),
            f_geometry_column TEXT(256), styleName TEXT(30), styleQML TEXT,
            styleSLD TEXT, useAsDefault BOOLEAN, description TEXT, owner TEXT(30),
            ui TEXT(30), update_time DATETIME DEFAULT CURRENT_TIMESTAMP)""")
        con.execute("""INSERT OR IGNORE INTO gpkg_contents
            (table_name, data_type, identifier, last_change)
            VALUES ('layer_styles', 'attributes', 'layer_styles',
                    strftime('%Y-%m-%dT%H:%M:%fZ','now'))""")
        for lag, qml in stile.items():
            con.execute("DELETE FROM layer_styles WHERE f_table_name = ?", (lag,))
            con.execute("""INSERT INTO layer_styles (f_table_catalog, f_table_schema,
                f_table_name, f_geometry_column, styleName, styleQML, styleSLD,
                useAsDefault, description, owner, ui)
                VALUES ('', '', ?, ?, ?, ?, '', 1, 'arealdaekke.py', '', '')""",
                        (lag, geomkol.get(lag, "geom"), lag, qml))
        con.commit()
    finally:
        con.close()


def dk_tal(x, dec=0):
    tekst = f"{x:,.{dec}f}"
    return tekst.replace(",", "X").replace(".", ",").replace("X", ".")


def skriv_tif(sti, data, transform, dtype, nodata=None, farver=None):
    profil = {"driver": "GTiff", "height": data.shape[-2], "width": data.shape[-1],
              "count": 1, "dtype": dtype, "crs": CRS, "transform": transform,
              "compress": "deflate"}
    if nodata is not None:
        profil["nodata"] = nodata
    with rasterio.open(sti, "w", **profil) as dst:
        dst.write(data.astype(dtype), 1)
        if farver:
            dst.write_colormap(1, {kode: (*rgb, 255) for kode, rgb in farver.items()})


# =============================================================================
# NATURLAG OG STILE
# =============================================================================
NATUR_NAVNE = {2: "Træer", 3: "Krat og trægrupper"}


def lav_naturlag(cirkler, pa, p):
    """Træer (cirkler) og krat (polygoner fra arealdaekke), der hver for sig eller
    sammen danner sammenhængende flader >= natur_min_areal."""
    from shapely.ops import unary_union as uu
    dele = []
    if cirkler is not None and len(cirkler):
        c = cirkler.copy()
        c["kode"] = 2
        dele.append(c[["kode", "hoejde_m", "krone_m2", "geometry"]])
    if pa is not None and len(pa):
        k = pa[pa.kode == 3][["geometry"]].copy()
        if len(k):
            k["kode"] = 3
            k["hoejde_m"] = None
            k["krone_m2"] = None
            dele.append(k)
    if not dele:
        return None
    alle = gpd.GeoDataFrame(pd.concat(dele, ignore_index=True), crs=CRS)
    enheder = [g for g in getattr(uu(list(alle.geometry)), "geoms", [uu(list(alle.geometry))])
               if g.area >= p["natur_min_areal"]]
    if not enheder:
        return None
    enh = gpd.GeoDataFrame(geometry=enheder, crs=CRS)
    behold = alle.geometry.apply(lambda g: bool(enh.intersects(g).any()))
    natur = alle[behold].reset_index(drop=True)
    natur["element"] = natur.kode.map(NATUR_NAVNE)
    natur["areal_m2"] = natur.geometry.area.round(1)
    return natur[["kode", "element", "hoejde_m", "krone_m2", "areal_m2", "geometry"]]


def _qml_ramme(renderer, felter=""):
    return ("<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>"
            '<qgis version="3.34" styleCategories="AllStyleCategories">'
            f"{renderer}{felter}</qgis>")


def _opt(navn, vaerdi):
    return f'<Option name="{navn}" type="QString" value="{vaerdi}"/>'


def qml_kontur(rgb, bredde_mm=0.6):
    lag = ('<layer class="SimpleFill" enabled="1" locked="0" pass="0"><Option type="Map">'
           + _opt("color", "0,0,0,0") + _opt("style", "no")
           + _opt("outline_color", f"{rgb[0]},{rgb[1]},{rgb[2]},255")
           + _opt("outline_style", "solid") + _opt("outline_width", bredde_mm)
           + _opt("outline_width_unit", "MM") + "</Option>"
           f'<prop k="color" v="0,0,0,0"/><prop k="style" v="no"/>'
           f'<prop k="outline_color" v="{rgb[0]},{rgb[1]},{rgb[2]},255"/>'
           f'<prop k="outline_width" v="{bredde_mm}"/><prop k="outline_width_unit" v="MM"/>'
           "</layer>")
    return _qml_ramme('<renderer-v2 type="singleSymbol" symbollevels="0" forceraster="0" '
                      'enableorderby="0"><symbols><symbol type="fill" name="0" alpha="1" '
                      f'clip_to_extent="1" force_rhr="0">{lag}</symbol></symbols></renderer-v2>')


def qml_punkt(rgb, stoerrelse_mm=3.5):
    farve = f"{rgb[0]},{rgb[1]},{rgb[2]},255"
    lag = ('<layer class="SimpleMarker" enabled="1" locked="0" pass="0"><Option type="Map">'
           + _opt("name", "circle") + _opt("color", farve) + _opt("size", stoerrelse_mm)
           + _opt("size_unit", "MM") + _opt("outline_color", "255,255,255,255")
           + _opt("outline_width", "0.4") + _opt("outline_width_unit", "MM") + "</Option>"
           f'<prop k="name" v="circle"/><prop k="color" v="{farve}"/>'
           f'<prop k="size" v="{stoerrelse_mm}"/><prop k="size_unit" v="MM"/>'
           '<prop k="outline_color" v="255,255,255,255"/></layer>')
    return _qml_ramme('<renderer-v2 type="singleSymbol" symbollevels="0" forceraster="0" '
                      'enableorderby="0"><symbols><symbol type="marker" name="0" alpha="1" '
                      f'clip_to_extent="1" force_rhr="0">{lag}</symbol></symbols></renderer-v2>')


def qml_naturorienteret():
    farve = "40,80,30"
    lag = ('<layer class="SimpleFill" enabled="1" locked="0" pass="0"><Option type="Map">'
           + _opt("color", f"{farve},110") + _opt("style", "solid")
           + _opt("outline_color", f"{farve},255") + _opt("outline_style", "solid")
           + _opt("outline_width", "0.5") + _opt("outline_width_unit", "MM") + "</Option>"
           f'<prop k="color" v="{farve},110"/><prop k="outline_color" v="{farve},255"/>'
           '<prop k="outline_width" v="0.5"/><prop k="outline_width_unit" v="MM"/></layer>')
    felter = ('<defaults><default field="areal_m2" expression="round($area, 1)" '
              'applyOnUpdate="1"/></defaults>')
    return _qml_ramme('<renderer-v2 type="singleSymbol" symbollevels="0" forceraster="0" '
                      'enableorderby="0"><symbols><symbol type="fill" name="0" alpha="1" '
                      f'clip_to_extent="1" force_rhr="0">{lag}</symbol></symbols></renderer-v2>',
                      felter)


# =============================================================================
# EXCEL OG GEOPACKAGE
# =============================================================================
def arealer_fra_polygoner_lag(gdf):
    """m² pr. klassekode ud fra polygonernes geometri."""
    if gdf is None or gdf.empty:
        return {}
    return gdf.assign(_a=gdf.geometry.area).groupby("kode")["_a"].sum().to_dict()


def lav_tabeller(klasse_m2, trae_m2, matrikel_m2=None, ekstra_info=None, klasser_def=None,
                 antal=None, grupper=None):
    """Arealfordeling og klassetabel. Arealer skaleres, så summen svarer til
    matriklens polygonareal (polygonerne afviger lidt efter udglatning)."""
    kd_navne = klasser_def or KLASSER
    total_pol = sum(klasse_m2.values())
    faktor = (matrikel_m2 / total_pol) if (matrikel_m2 and total_pol) else 1.0
    total = total_pol * faktor
    m2 = {k: v * faktor for k, v in klasse_m2.items()}

    def pct(x):
        return round(100 * x / total, 1) if total else 0.0

    fordeling = [{"Kategori": navn, "Areal (m²)": round(sum(m2.get(k, 0) for k in koder)),
                  "Andel (%)": pct(sum(m2.get(k, 0) for k in koder)),
                  "Består af": ", ".join(kd_navne[k] for k in koder if k in kd_navne)}
                 for navn, koder in (grupper or GRUPPER)]
    fordeling.append({"Kategori": "I alt", "Areal (m²)": round(total), "Andel (%)": 100.0,
                      "Består af": ""})
    fordeling.append({"Kategori": "", "Areal (m²)": None, "Andel (%)": None, "Består af": ""})
    fordeling.append({"Kategori": "Trædække", "Areal (m²)": round(trae_m2 * faktor),
                      "Andel (%)": pct(trae_m2 * faktor),
                      "Består af": "Alle trækroner (over 1,5 m med top over 3 m), også over "
                                   "befæstet. Lægges ikke sammen med arealfordelingen."})
    antal = antal or {}
    klasser = [{"Klasse": n, "Kode": k, "Areal (m²)": round(m2.get(k, 0)),
                "Andel (%)": pct(m2.get(k, 0)), "Antal træer": antal.get(k)}
               for k, n in kd_navne.items()]
    klasser.append({"Klasse": "I alt", "Kode": None, "Areal (m²)": round(total),
                    "Andel (%)": 100.0})
    for navn, vaerdi in (ekstra_info or {}).items():
        klasser.append({"Klasse": navn, "Kode": None, "Areal (m²)": round(vaerdi * faktor),
                        "Andel (%)": pct(vaerdi * faktor)})
    klasser = pd.DataFrame(klasser)
    klasser["Kode"] = klasser["Kode"].astype("Int64")
    if klasser["Antal træer"].notna().any():
        klasser["Antal træer"] = klasser["Antal træer"].astype("Int64")
    else:
        klasser = klasser.drop(columns=["Antal træer"])
    fordeling = pd.DataFrame(fordeling)
    fordeling["Areal (m²)"] = fordeling["Areal (m²)"].astype("Int64")
    return fordeling, klasser


def skriv_excel(sti, fordeling, klasser, om, klasse_m2_skaleret=None, trae_m2=0.0,
                grupper=None, klasser_def=None, titel="", kroneareal_m2=0.0,
                naturorienteret_m2=0.0):
    """Excel med arket Arealfordeling (formler, indtastningsfelt til ekstensiv græs og
    lagkagediagram), Klasser og Om opgørelsen."""
    from openpyxl import Workbook
    from openpyxl.chart import PieChart, Reference
    from openpyxl.styles import Font, Border, Side, Alignment
    grupper = grupper or GRUPPER
    kd = klasser_def or KLASSER
    m2 = klasse_m2_skaleret or {}
    wb = Workbook()
    ws = wb.active
    ws.title = "Arealfordeling"
    fed = Font(bold=True)
    tynd = Side(style="thin")
    ramme = Border(left=tynd, right=tynd, top=tynd, bottom=tynd)
    ws["A1"] = "Arealfordeling" + (f": {titel}" if titel else "")
    ws["A1"].font = Font(bold=True, size=14)
    ws["A3"] = "Ekstensiv græs / naturgræs (m²)"
    ws["A3"].font = fed
    ws["B3"] = 0
    ws["B3"].border = ramme
    ws["B3"].number_format = "#,##0"
    ws["C3"] = "Indtast arealet. Det trækkes fra græs og lægges til natur."
    # Klasser fra kortet (de værdier, formlerne regner på)
    start_k = 17
    ws.cell(row=start_k - 1, column=1, value="Klasser fra kortet").font = fed
    ws.cell(row=start_k, column=1, value="Klasse").font = fed
    ws.cell(row=start_k, column=2, value="Kode").font = fed
    ws.cell(row=start_k, column=3, value="Areal (m²)").font = fed
    celle_for = {}
    for i, (kode, navn) in enumerate(kd.items(), start=1):
        r = start_k + i
        ws.cell(row=r, column=1, value=navn)
        ws.cell(row=r, column=2, value=kode)
        c = ws.cell(row=r, column=3, value=round(m2.get(kode, 0)))
        c.number_format = "#,##0"
        celle_for[kode] = f"C{r}"
    r_no = start_k + len(kd) + 1
    ws.cell(row=r_no, column=1, value="Naturorienteret græs (indtegnet i QGIS)")
    c = ws.cell(row=r_no, column=3, value=round(naturorienteret_m2))
    c.number_format = "#,##0"
    naturo = f"C{r_no}"
    graes = celle_for.get(4, "0")
    ws["C4"] = (f'=IF(B3+{naturo}>{graes},"Bemærk: ekstensiv og naturorienteret græs er større '
                f'end græsarealet ("&TEXT({graes},"#,##0")&" m²)","")')
    # Arealfordeling med formler
    ws["A6"], ws["B6"], ws["C6"], ws["D6"] = "Kategori", "Areal (m²)", "Andel", "Består af"
    for c in ("A6", "B6", "C6", "D6"):
        ws[c].font = fed
    for i, (navn, koder) in enumerate(grupper):
        r = 7 + i
        led = [celle_for[k] for k in koder if k in celle_for]
        formel = "+".join(led) if led else "0"
        tekst = ", ".join(kd[k] for k in koder if k in kd)
        if navn == "Grønt":
            formel += f"-B3-{naturo}"
            tekst += " (minus ekstensivt og naturorienteret græs)"
        elif navn == "Natur":
            formel += f"+B3+{naturo}"
            tekst += ", ekstensivt og naturorienteret græs"
        ws.cell(row=r, column=1, value=navn)
        ws.cell(row=r, column=2, value="=" + formel).number_format = "#,##0"
        ws.cell(row=r, column=3, value=f"=IF($B$11=0,0,B{r}/$B$11)").number_format = "0.0%"
        ws.cell(row=r, column=4, value=tekst)
    ws["A11"] = "I alt"
    ws["A11"].font = fed
    ws["B11"] = "=SUM(B7:B10)"
    ws["B11"].number_format = "#,##0"
    ws["B11"].font = fed
    ws["C11"] = "=IF($B$11=0,0,1)"
    ws["C11"].number_format = "0.0%"
    ws["A13"] = "Trædække (dækket areal)"
    ws["B13"] = round(trae_m2)
    ws["B13"].number_format = "#,##0"
    ws["C13"] = "=IF($B$11=0,0,B13/$B$11)"
    ws["C13"].number_format = "0.0%"
    ws["D13"] = ("Areal dækket af trækroner (træer med top på matriklen), set oppefra; "
                 "overlap tælles én gang. Lægges ikke sammen med arealfordelingen.")
    ws["A14"] = "Samlet kroneareal"
    ws["B14"] = round(kroneareal_m2)
    ws["B14"].number_format = "#,##0"
    ws["C14"] = "=IF($B$11=0,0,B14/$B$11)"
    ws["C14"].number_format = "0.0%"
    ws["D14"] = ("Summen af alle kronerne (hele kronen, også uden for skellet); overlap tæller "
                 "for hvert træ. Et funktionelt mål for kronerum.")
    # Lagkagediagram
    class LagkageUdenTitel(PieChart):
        """Lagkage uden automatisk titel (Excel viser ellers seriens navn som titel)."""
        def _write(self):
            from openpyxl.xml.functions import Element
            tree = super()._write()
            for el in tree:
                if el.tag.split("}")[-1] == "chart":
                    ns = el.tag[:-len("chart")]
                    el.insert(0, Element(f"{ns}autoTitleDeleted", val="1"))
            return tree

    diagram = LagkageUdenTitel()              # uden titel og etiketter; kun signaturforklaring
    diagram.add_data(Reference(ws, min_col=2, min_row=6, max_row=10), titles_from_data=True)
    diagram.set_categories(Reference(ws, min_col=1, min_row=7, max_row=10))
    diagram.legend.position = "r"
    diagram.height, diagram.width = 9, 13
    from openpyxl.chart.series import DataPoint
    for i, (navn, _) in enumerate(grupper):
        rgb = KATEGORI_FARVER.get(navn)
        if rgb:
            dp = DataPoint(idx=i)
            dp.graphicalProperties.solidFill = "%02X%02X%02X" % rgb
            dp.graphicalProperties.line.solidFill = "FFFFFF"
            diagram.series[0].dPt.append(dp)
    ws.add_chart(diagram, "F2")
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 12
    ws.column_dimensions["D"].width = 60
    for r in range(1, 30):
        ws.cell(row=r, column=4).alignment = Alignment(wrap_text=False)

    def ark_fra_df(navn, df):
        a = wb.create_sheet(navn)
        a.append(list(df.columns))
        for c in a[1]:
            c.font = fed
        for rk in df.itertuples(index=False):
            a.append([None if (isinstance(x, float) and np.isnan(x)) or x is pd.NA else
                      (int(x) if hasattr(x, "item") and float(x).is_integer() else x) for x in rk])
        for kol in a.columns:
            bredde = max(len(str(c.value)) if c.value is not None else 0 for c in kol)
            a.column_dimensions[kol[0].column_letter].width = min(max(bredde + 2, 10), 80)

    ark_fra_df("Klasser", klasser)
    ark_fra_df("Om opgørelsen", pd.DataFrame(list(om.items()), columns=["Emne", "Værdi"]))
    wb.save(sti)


def signatur_navne(klasse_m2=None, matrikel_m2=None, klasser_def=None):
    """Klassenavne til signaturforklaringen (uden arealer fra v5.5)."""
    return dict(klasser_def or KLASSER)


def skriv_tabel_i_gpkg(sti, navn, df):
    """Ikke-rumlig tabel i GeoPackage-filen (fx metadata eller arealfordeling)."""
    import sqlite3
    con = sqlite3.connect(sti)
    try:
        con.execute(f'DROP TABLE IF EXISTS "{navn}"')
        con.execute("DELETE FROM gpkg_contents WHERE table_name = ?", (navn,))
        kolonner = ", ".join(f'"{c}" TEXT' for c in df.columns)
        con.execute(f'CREATE TABLE "{navn}" (fid INTEGER PRIMARY KEY AUTOINCREMENT, {kolonner})')
        for _, r in df.iterrows():
            con.execute(f'INSERT INTO "{navn}" ({", ".join(chr(34) + c + chr(34) for c in df.columns)}) '
                        f'VALUES ({", ".join("?" for _ in df.columns)})',
                        [None if pd.isna(v) else str(v) for v in r.values])
        con.execute("""INSERT INTO gpkg_contents (table_name, data_type, identifier, last_change)
            VALUES (?, 'attributes', ?, strftime('%Y-%m-%dT%H:%M:%fZ','now'))""", (navn, navn))
        con.commit()
    finally:
        con.close()


def laes_tabel_fra_gpkg(sti, navn):
    import sqlite3
    con = sqlite3.connect(sti)
    try:
        return pd.read_sql_query(f'SELECT * FROM "{navn}"', con)
    except Exception:
        return None
    finally:
        con.close()


def skriv_gpkg(sti, areal_gdf, natur_gdf, geom, om):
    import pyogrio
    from shapely.geometry import Point
    if os.path.exists(sti):
        os.remove(sti)
    stile = {}
    if areal_gdf is not None and not areal_gdf.empty:
        areal_gdf.to_file(sti, layer="arealdaekke", driver="GPKG")
        stile["arealdaekke"] = qml_stil([k for k in KLASSER if k in set(areal_gdf.kode)],
                                        signatur_navne(), rediger=True)
    if natur_gdf is not None and len(natur_gdf):
        natur_gdf.to_file(sti, layer="natur", driver="GPKG")
        stile["natur"] = qml_stil([k for k in NATUR_NAVNE if k in set(natur_gdf.kode)], NATUR_NAVNE)
    tom = gpd.GeoDataFrame({"beskrivelse": pd.Series([], dtype=str),
                            "areal_m2": pd.Series([], dtype=float)},
                           geometry=gpd.GeoSeries([], crs=CRS), crs=CRS)
    pyogrio.write_dataframe(tom, sti, layer="naturorienteret", driver="GPKG",
                            geometry_type="Polygon", append=False)
    stile["naturorienteret"] = qml_naturorienteret()
    gpd.GeoDataFrame({"areal_m2": [round(geom.area, 1)]}, geometry=[geom], crs=CRS).to_file(
        sti, layer="matrikel", driver="GPKG")
    stile["matrikel"] = qml_kontur((30, 30, 30), 0.6)
    c = geom.centroid
    punkt = c if c.within(geom) else geom.representative_point()
    gpd.GeoDataFrame({"x": [round(punkt.x, 1)], "y": [round(punkt.y, 1)]},
                     geometry=[Point(punkt.x, punkt.y)], crs=CRS).to_file(
        sti, layer="centrum", driver="GPKG")
    stile["centrum"] = qml_punkt((220, 30, 30))
    try:
        gem_stile_i_gpkg(sti, stile)
    except Exception as e:   # farver er en bekvemmelighed; data er gemt uanset
        print(f"    Bemærk: farver kunne ikke gemmes i GeoPackage ({e})")
    skriv_tabel_i_gpkg(sti, "om_opgoerelsen",
                       pd.DataFrame(list(om.items()), columns=["emne", "vaerdi"]))


def genberegn(sti):
    """Laver Excel-arealfordelingen ud fra en (rettet) GeoPackage-fil."""
    sti = sti.strip().strip('"')
    if not os.path.exists(sti):
        sys.exit(f"Filen findes ikke: {sti}")
    areal = gpd.read_file(sti, layer="arealdaekke").to_crs(CRS)
    om_gl = laes_tabel_fra_gpkg(sti, "om_opgoerelsen")
    om_gl = dict(zip(om_gl.emne, om_gl.vaerdi)) if om_gl is not None else {}
    script = str(om_gl.get("Script", ""))
    kd = KLASSER_V50 if "v5.0" in script else KLASSER_V51 if "v5.1" in script else KLASSER
    grp = GRUPPER_V50 if kd is KLASSER_V50 else GRUPPER_V51 if kd is KLASSER_V51 else GRUPPER
    if kd is not KLASSER:
        print(f"  Filen er lavet med {script.split()[-1]} og genberegnes med dens klasser.")
    ukendte = sorted(set(areal.kode.dropna().astype(int)) - set(kd))
    if ukendte:
        print(f"  Bemærk: ukendte koder ignoreres: {ukendte}")
    areal = areal[areal.kode.isin(list(kd))]
    try:
        trae = gpd.read_file(sti, layer="traedaekke").to_crs(CRS)      # filer før v5.5
    except Exception:
        trae = None
    try:
        naturo = gpd.read_file(sti, layer="naturorienteret").to_crs(CRS)
        naturo = naturo[naturo.geometry.notna() & ~naturo.geometry.is_empty]
    except Exception:
        naturo = None
    try:
        matrikel_m2 = float(om_gl.get("Matrikel, polygonareal (m²)", "nan"))
        matrikel_m2 = None if math.isnan(matrikel_m2) else matrikel_m2
    except ValueError:
        matrikel_m2 = None
    klasse_m2 = {int(k): v for k, v in arealer_fra_polygoner_lag(areal).items()}
    def tal(noegle):
        try:
            return float(om_gl.get(noegle))
        except (TypeError, ValueError):
            return None
    trae_m2 = tal("Trædække (m²)")
    if trae_m2 is None:
        trae_m2 = (float(trae.union_all().intersection(areal.union_all()).area)
                   if trae is not None and len(trae) else 0.0)
    kroneareal_m2 = tal("Samlet kroneareal (m²)") or 0.0
    naturo_m2 = 0.0
    if naturo is not None and len(naturo):
        graes = areal[areal.kode == 4]
        if len(graes):
            naturo_m2 = float(naturo.union_all().intersection(graes.union_all()).area)
        print(f"  Naturorienteret græs (indtegnet): {dk_tal(naturo_m2)} m² flyttes fra Grønt til Natur")
    ekstra = ({"Naturelementer i alt": sum(klasse_m2.get(k, 0) for k in NATUR_KODER)}
              if kd is not KLASSER_V50 else None)
    antal = {8: int((areal.kode == 8).sum())} if kd is KLASSER else None
    fordeling, klasser = lav_tabeller(klasse_m2, trae_m2, matrikel_m2, ekstra, kd, antal, grp)
    try:   # opdatér arealerne i signaturforklaringen
        stile = {"arealdaekke": qml_stil([k for k in kd if k in klasse_m2],
                                         signatur_navne(klasse_m2, matrikel_m2, kd),
                                         rediger=True, klasser_def=kd)}
        gem_stile_i_gpkg(sti, stile)
        print("  Signaturforklaringen er opdateret. Genindlæs laget i QGIS for at se den.")
    except Exception as e:
        print(f"  Bemærk: signaturforklaringen kunne ikke opdateres ({e}). Er filen i "
              "redigeringstilstand i QGIS? Gem, og prøv igen.")
    om = {"Genberegnet": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
          "Grundlag": f"Polygoner i {os.path.basename(sti)} (rettet manuelt i QGIS)",
          "Genberegnet med": f"arealdaekke_v{VERSION.replace('.', '_')}.py (v{VERSION})",
          "Naturorienteret græs, indtegnet (m²)": round(naturo_m2)}
    om.update({k: v for k, v in om_gl.items() if k not in om})
    stamme = os.path.splitext(sti)[0]
    for endelse in ("_rettet", "_arealdaekke"):          # VKR1_arealdaekke_rettet -> VKR1
        if stamme.endswith(endelse):
            stamme = stamme[: -len(endelse)]
    ud = stamme + "_arealer_rettet.xlsx"
    tot = sum(klasse_m2.values())
    faktor = (matrikel_m2 / tot) if (matrikel_m2 and tot) else 1.0
    skriv_excel(ud, fordeling, klasser, om, {k: v_ * faktor for k, v_ in klasse_m2.items()},
                trae_m2, grp, kd, titel=os.path.basename(stamme) + " (rettet)",
                kroneareal_m2=kroneareal_m2, naturorienteret_m2=naturo_m2 * faktor)
    print("  Arealfordeling (rettet, inkl. indtegnet naturorienteret græs):")
    total = float(fordeling.loc[fordeling.Kategori == "I alt", "Areal (m²)"].iloc[0])
    flyt = naturo_m2 * faktor
    for _, r in fordeling.iterrows():
        if r.Kategori and pd.notna(r["Areal (m²)"]):
            m2 = float(r["Areal (m²)"]) + (-flyt if r.Kategori == "Grønt" else
                                           flyt if r.Kategori == "Natur" else 0)
            print(f"    {r.Kategori:<10} {dk_tal(m2):>10} m²  ({dk_tal(100 * m2 / total, 1)} %)")
    print("  Ekstensiv græs indtastes i Excel-filen og er ikke med her.")
    print(f"\n  Gemt: {ud}")
    return ud


# =============================================================================
# KØRSEL PR. AREAL
# =============================================================================
def skriv_tabel(df, stamme):
    df.to_excel(stamme + ".xlsx", index=False)


def koer_areal(df, areal_id, geom, meta, args, valgte_lag, lokale_bygninger):
    res = P["oploesning_m"]
    celle = res * res
    transform, bredde, hoejde, bbox = lav_grid(geom.bounds, res, P["buffer_m"])
    print(f"  {areal_id}: {geom.area:,.0f} m², grid {bredde} x {hoejde} celler")

    # Bygninger og søer fra GeoDanmark
    if lokale_bygninger is not None:
        byg = lokale_bygninger.cx[bbox[0]:bbox[2], bbox[1]:bbox[3]]
    else:
        byg = df.wfs_hent(URL["geodanmark_wfs"], valgte_lag["bygning"], bbox=bbox)
    byg = byg[byg.geometry.notna() & byg.geom_type.isin(["Polygon", "MultiPolygon"])]
    byg_maske = np.zeros((hoejde, bredde), dtype=bool)
    if not byg.empty:
        byg_maske = rasterize(((g, 1) for g in byg.geometry), out_shape=(hoejde, bredde),
                              transform=transform, fill=0, dtype="uint8").astype(bool)
    areal_maske = rasterize([(geom, 1)], out_shape=(hoejde, bredde), transform=transform,
                            fill=0, dtype="uint8").astype(bool)
    vand_maske = np.zeros((hoejde, bredde), dtype=bool)
    antal_soeer = 0
    soe_geoms = []
    if valgte_lag.get("soe"):
        soe = df.wfs_hent(URL["geodanmark_wfs"], valgte_lag["soe"], bbox=bbox)
        soe = soe[soe.geometry.notna() & soe.geom_type.isin(["Polygon", "MultiPolygon"])]
        antal_soeer = int(len(soe))
        soe_geoms = list(soe.geometry)
        if antal_soeer:
            vand_maske = rasterize(((g, 1) for g in soe.geometry), out_shape=(hoejde, bredde),
                                   transform=transform, fill=0, dtype="uint8").astype(bool)

    # Højdemodel -> nDSM
    dtm = hent_wcs(df, valgte_lag["dtm"], transform, bredde, hoejde)
    dsm = hent_wcs(df, valgte_lag["dsm"], transform, bredde, hoejde)
    ndsm = np.clip(dsm - dtm, 0, None)
    manglende_hoejde = float(np.isnan(ndsm[areal_maske]).mean() * 100)
    if P["ndsm_medianfilter"]:
        ndsm = ndimage.median_filter(np.nan_to_num(ndsm, nan=0.0), size=P["ndsm_medianfilter"])

    # Ortofoto -> signaler
    har_nir = valgte_lag["orto_cir"] is not None
    if har_nir:
        billede = hent_wms(df, valgte_lag["orto_cir"], transform, bredde, hoejde)
        vi = ndvi_fra_cir(billede)
        vi_veg_min, krat_vi_min, indeks = P["ndvi_veg_min"], P["ved_ndvi_min"], "NDVI (CIR)"
    else:
        billede = hent_wms(df, valgte_lag["orto_rgb"], transform, bredde, hoejde)
        vi = exg_fra_rgb(billede)
        vi_veg_min, krat_vi_min, indeks = P["exg_veg_min"], P["krat_exg_min"], "ExG (RGB)"
    lys = billede.astype(np.float32).mean(axis=0)
    rgb = hent_wms(df, valgte_lag["orto_rgb"], transform, bredde, hoejde) if har_nir else billede
    roedhed = roedhed_fra_rgb(rgb)
    nir_overskud = (billede[0].astype(np.float32) - billede[1].astype(np.float32)) if har_nir \
        else None
    if args.ndvi_otsu:
        lav = areal_maske & ~byg_maske & (ndsm < P["krat_min_hoejde"])
        t = otsu_taerskel(vi[lav])
        if t is not None:
            vi_veg_min = t

    # Klassifikation
    jord = klassificer_jord(byg_maske, vand_maske, vi, vi_veg_min, roedhed, P)
    s_raa, _ = find_strukturer(ndsm, vi, krat_vi_min, byg_maske, jord, P, nir_overskud)
    hoej = np.nan_to_num(ndsm, nan=0.0) >= P["krat_min_hoejde"]
    jord = fyld_under_kroner(jord, (s_raa > 0) | (hoej & ~byg_maske), areal_maske)
    laast = byg_maske | vand_maske
    jord_g = flertal(np.where(areal_maske, jord, 0), areal_maske, P["udglatning_jord_px"],
                     laast=laast)
    v_klasser, kroner, antal_traeer = klassificer_vedplanter(s_raa, ndsm, areal_maske, P)
    ved_g = flertal(np.where(areal_maske, v_klasser, 0), areal_maske, P["udglatning_ved_px"],
                    med_nul=True)
    k = jord_g.copy()
    over = (ved_g > 0) & ~np.isin(jord_g, LAASTE_KODER) & areal_maske
    k[over] = ved_g[over]                                    # set oppefra: vedplanter øverst
    k = generaliser(k, areal_maske, P, mmu={5: P["mmu_befaestet_m2"], 7: P["mmu_haek_m2"]})
    trae = flertal(np.where(areal_maske & kroner, 2, 0).astype(np.uint8), areal_maske,
                   P["udglatning_ved_px"], med_nul=True)
    trae = generaliser(trae, areal_maske, P, med_nul=True, laaste=(),
                       mmu={2: P["mmu_trae_m2"], 0: P["mmu_trae_m2"]})
    trae[byg_maske] = 0
    trae_over_bef = float(((trae > 0) & (jord_g == 5) & areal_maske).sum() * celle)

    # Træer som cirkler (top på matriklen)
    alle_cirkler = traekroner_som_cirkler(kroner, ndsm, transform, P)
    cirkler = (alle_cirkler[alle_cirkler.geometry.centroid.within(geom)].reset_index(drop=True)
               if len(alle_cirkler) else alle_cirkler)
    store = (cirkler[cirkler.krone_m2 >= P["natur_min_areal"]] if len(cirkler) else cirkler)

    # Polygoner: rasterklasser, derefter præcise bygninger, søer og store træer (cirkler)
    k[k == 8] = 3                     # runde rasterkroner afløses af cirklerne for store træer
    pa = polygoniser(k, areal_maske, transform, KLASSER, P)
    pa = indsaet_vektorflader(pa, geom, [(1, list(byg.geometry)), (6, soe_geoms),
                                         (8, list(store.geometry))])
    antal_traeer = {"store": int(len(store)), "by": 0}
    if len(cirkler) and pa is not None:
        smaa = cirkler[cirkler.krone_m2 < P["natur_min_areal"]]
        hbt = pa[pa.kode == 7]
        if len(smaa) and len(hbt):
            antal_traeer["by"] = int(smaa.geometry.centroid.within(hbt.union_all()).sum())
    klasse_m2 = arealer_fra_polygoner_lag(pa)
    trae_m2 = float(cirkler.union_all().intersection(geom).area) if len(cirkler) else 0.0
    kroneareal_m2 = float(cirkler.geometry.area.sum()) if len(cirkler) else 0.0
    natur_gdf = lav_naturlag(cirkler, pa, P)
    natur_m2 = sum(klasse_m2.get(kd, 0) for kd in NATUR_KODER)
    fordeling, klasser = lav_tabeller(
        klasse_m2, trae_m2, geom.area,
        {"Naturelementer i alt (store træer + krat og trægrupper)": natur_m2,
         "Trækroner over befæstet (indgår i grønt)": trae_over_bef},
        antal={8: antal_traeer["store"], 7: antal_traeer["by"]})

    reg = meta.get("registreret_areal")
    orto = valgte_lag["orto_cir"] or valgte_lag["orto_rgb"]
    om = {
        "Ejendom": str(areal_id),
        "Matrikler": "; ".join(meta.get("matrikler") or []) or "egne polygoner",
        "Matrikel, polygonareal (m²)": round(geom.area, 1),
        "Matrikel, registreret areal (m²)": reg if reg is not None else "",
        "Kørt": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Script": f"arealdaekke_v{VERSION.replace('.', '_')}.py (v{VERSION})",
        "Ortofoto": orto + (f" (årgang {valgte_lag['orto_aar']})" if valgte_lag.get("orto_aar") else ""),
        "Vegetationsindeks": indeks,
        "Bygninger og søer": f"GeoDanmark ({len(byg)} bygninger, {antal_soeer} søer)",
        "Træer med top på matriklen": int(len(cirkler)),
        "Trædække (m²)": round(trae_m2),
        "Samlet kroneareal (m²)": round(kroneareal_m2),
        "Opgørelse": "Set oppefra. Arealer fra polygonerne, skaleret til matriklens polygonareal.",
        "Kilde": "Indeholder data fra Klimadatastyrelsen (Matriklen, GeoDanmark, Danmarks "
                 "Højdemodel, GeoDanmark Ortofoto forår).",
        "Parametre": json.dumps(P, ensure_ascii=False),
    }

    # Skriv filer
    mappe = os.path.join(args.ud, str(areal_id))          # én mappe pr. ejendom
    os.makedirs(mappe, exist_ok=True)
    stamme = os.path.join(mappe, f"{areal_id}_v{VERSION.replace('.', '_')}")
    faktor = geom.area / sum(klasse_m2.values()) if klasse_m2 else 1.0
    skriv_excel(stamme + "_arealer.xlsx", fordeling, klasser, om,
                {k: v_ * faktor for k, v_ in klasse_m2.items()}, trae_m2,
                titel=str(areal_id), kroneareal_m2=kroneareal_m2)
    skriv_gpkg(stamme + "_arealdaekke.gpkg", pa, natur_gdf, geom, om)
    skriv_tif(stamme + "_arealdaekke.tif", k, transform, "uint8", nodata=0, farver=KLASSE_FARVER)
    if args.gem_mellemlag:
        signaler = {"ndsm": ndsm, "vegetationsindeks": vi, "roedhed": roedhed,
                    "tekstur": tekstur_fra(billede[0]),
                    "lysstyrke": rgb.astype(np.float32).mean(axis=0) / 255,
                    "gulhed": gulhed_fra_rgb(rgb), "roed_groen": roed_groen_fra_rgb(rgb)}
        for navn, v in signaler.items():
            skriv_tif(f"{stamme}_{navn}.tif", np.where(areal_maske, v, -9999), transform,
                      "float32", nodata=-9999)
    if getattr(args, "kalibreringspunkter", None):
        kalibrering(args.kalibreringspunkter, transform, jord_g, areal_maske,
                    {"ndvi": vi, "roedhed": roedhed, "ndsm": ndsm, "lysstyrke": lys},
                    KLASSER, stamme)

    antal_pol = {KLASSER[kd]: int((pa.kode == kd).sum()) for kd in KLASSER
                 if pa is not None and (pa.kode == kd).any()}
    log = {"script": f"arealdaekke.py v{VERSION}", "koert": dt.datetime.now().isoformat(timespec="seconds"),
           "areal_id": str(areal_id), "polygonareal_m2": round(geom.area, 1),
           "registreret_areal_m2": reg, "matrikler": meta.get("matrikler"),
           "vegetationsindeks": indeks, "anvendt_vegetationsgraense": round(float(vi_veg_min), 4),
           "celler_uden_hoejdedata_pct": round(manglende_hoejde, 2),
           "antal_bygningspolygoner": int(len(byg)), "antal_soepolygoner": antal_soeer,
           "antal_polygoner_pr_klasse": antal_pol,
           "traer_med_top_paa_matriklen": int(len(cirkler)),
           "traedaekke_m2": round(trae_m2), "samlet_kroneareal_m2": round(kroneareal_m2),
           "antal_store_traeer": antal_traeer["store"], "antal_bytraeer": antal_traeer["by"],
           "arealfordeling": fordeling.dropna(subset=["Areal (m²)"]).set_index("Kategori")
           ["Areal (m²)"].to_dict(),
           "lag": valgte_lag, "parametre": P, "kilde": om["Kilde"]}
    with open(stamme + "_log.json", "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2, default=str)

    if manglende_hoejde > 1:
        print(f"    ADVARSEL: {manglende_hoejde:.1f} % af arealet mangler højdedata")
    for _, r in fordeling.iterrows():
        if r.Kategori:
            print(f"    {r.Kategori:<10} {dk_tal(r['Areal (m²)']):>10} m²  "
                  f"({dk_tal(r['Andel (%)'], 1)} %)")
    print("    Polygoner: " + ", ".join(f"{n} {a}" for n, a in antal_pol.items()))
    print(f"    Store træer: {antal_traeer['store']}, bytræer: {antal_traeer['by']}")

    raekke = {"id": areal_id, "polygonareal_m2": round(geom.area, 1), "registreret_areal_m2": reg}
    for _, r in fordeling.iterrows():
        if r.Kategori:
            raekke[f"{r.Kategori} (m²)"] = r["Areal (m²)"]
            raekke[f"{r.Kategori} (%)"] = r["Andel (%)"]
    return raekke


# =============================================================================
# KALIBRERING (punkter fra kommandolinjen)
# =============================================================================
def kalibrering(sti, transform, k, areal_maske, lag, navne, stamme):
    """Punkter med feltet manuel_klasse (kode 1-6 og 9). Gemmer værdier pr. punkt og
    udskriver en krydstabel (manuel klasse mod scriptets klasse)."""
    sti = sti.strip().strip('"')
    pkt = gpd.read_file(sti)
    pkt = pkt.set_crs(CRS) if pkt.crs is None else pkt.to_crs(CRS)
    if "manuel_klasse" not in pkt.columns:
        print(f"    Kalibrering sprunget over: feltet manuel_klasse mangler i {sti}")
        return
    raekker = []
    for _, p in pkt.iterrows():
        if p.geometry is None or p.geometry.is_empty:
            continue
        r, c = rasterio.transform.rowcol(transform, p.geometry.x, p.geometry.y)
        if not (0 <= r < k.shape[0] and 0 <= c < k.shape[1]) or not areal_maske[r, c]:
            continue
        manuel = GAMLE_KODER.get(int(p["manuel_klasse"]), int(p["manuel_klasse"]))
        if manuel == 0:
            continue
        rk = {"manuel_klasse": manuel, "script_klasse": int(k[r, c])}
        rk.update({navn: round(float(v[r, c]), 3) for navn, v in lag.items()})
        raekker.append(rk)
    if not raekker:
        print("    Kalibrering: ingen punkter inden for arealet")
        return
    tab = pd.DataFrame(raekker)
    tab["enig"] = tab.manuel_klasse == tab.script_klasse
    skriv_tabel(tab, stamme + "_kalibrering")
    kort = {kode: navn.split(" (")[0] for kode, navn in navne.items()}
    kryds = pd.crosstab(tab.manuel_klasse.map(kort), tab.script_klasse.map(kort),
                        rownames=["manuel"], colnames=["script"])
    print(f"\n    Kalibrering: {len(tab)} punkter, enighed {100 * tab.enig.mean():.0f} %")
    print("    " + kryds.to_string().replace("\n", "\n    "))
    print("\n    Median pr. manuel klasse:")
    med = tab.groupby(tab.manuel_klasse.map(kort))[list(lag)].median().round(3)
    print("    " + med.to_string().replace("\n", "\n    "))


# =============================================================================
# INDLÆSNING AF AREALER
# =============================================================================
def arealer_fra_polygoner(sti, id_felt):
    gdf = gpd.read_file(sti)
    gdf = gdf.set_crs(CRS) if gdf.crs is None else gdf.to_crs(CRS)
    if id_felt not in gdf.columns:
        sys.exit(f"Feltet '{id_felt}' findes ikke. Felter: {list(gdf.columns)}")
    for areal_id, gruppe in gdf.groupby(id_felt):
        yield areal_id, unary_union(gruppe.geometry), {"matrikler": None,
                                                       "registreret_areal": None}


def arealer_fra_matrikler(df, liste):
    """liste: [{"id":..., "bfe":...} eller {"id":..., "ejerlav":..., "matrikelnr":...}].
    Poster med samme id lægges sammen til én ejendom."""
    grupper = {}
    for post in liste:
        grupper.setdefault(post["id"], []).append(post)
    fe, fn = LAG["matrikel_felt_ejerlav"], LAG["matrikel_felt_nr"]
    for areal_id, poster in grupper.items():
        try:
            dele = [hent_bfe(df, p["bfe"]) if p.get("bfe")
                    else hent_matrikel(df, p["ejerlav"], p["matrikelnr"]) for p in poster]
        except Exception as e:   # én fejlende ejendom må ikke stoppe resten
            yield areal_id, None, {"fejl": str(e)}
            continue
        alle = gpd.GeoDataFrame(pd.concat(dele, ignore_index=True), crs=CRS)
        if fe in alle.columns and fn in alle.columns:
            alle = alle.drop_duplicates(subset=[fe, fn])
        print(f"  {areal_id}: {len(alle)} matrikel(er) fundet")
        matrikler = []
        for _, r in alle.iterrows():
            tekst = f"{r.get(fn, '?')}, ejerlavskode {r.get(fe, '?')}"
            areal = r.get("registreretAreal")
            print(f"    {tekst}" + (f", registreret areal {areal} m²"
                                    if pd.notna(areal) else ""))
            matrikler.append(tekst)
        yield areal_id, unary_union(list(alle.geometry)), {
            "matrikler": matrikler, "registreret_areal": registreret_areal(alle)}


def laes_matrikelliste(sti):
    tabel = pd.read_csv(sti, sep=None, engine="python", dtype=str, encoding="utf-8-sig")
    tabel.columns = [c.strip().lower() for c in tabel.columns]
    har_bfe = "bfe" in tabel.columns
    har_mat = {"ejerlav", "matrikelnr"} <= set(tabel.columns)
    if "id" not in tabel.columns or not (har_bfe or har_mat):
        sys.exit("Matrikellisten skal have kolonnen id og enten bfe "
                 "eller ejerlav og matrikelnr.")
    tabel = tabel.fillna("")
    liste = []
    for _, r in tabel.iterrows():
        if har_bfe and str(r["bfe"]).strip():
            liste.append({"id": r["id"].strip(), "bfe": str(r["bfe"]).strip()})
        elif har_mat and str(r["ejerlav"]).strip():
            liste.append({"id": r["id"].strip(), "ejerlav": r["ejerlav"].strip(),
                          "matrikelnr": r["matrikelnr"].strip()})
    return liste


# =============================================================================
# LAGVALG OG FORBINDELSESTEST
# =============================================================================
def vaelg_lag(df, lokale_bygninger):
    valgt = dict(LAG)
    if valgt["bygning"] is None and lokale_bygninger is None:
        navne = df.lagnavne(URL["geodanmark_wfs"], "WFS")
        valgt["bygning"] = find_lag(navne, "bygning")
        if valgt["bygning"] is None:
            sys.exit("Fandt intet bygningslag i GeoDanmark WFS. Angiv LAG['bygning'] "
                     "eller brug --bygninger.")
    if valgt.get("soe") is None and lokale_bygninger is None:
        valgt["soe"] = find_lag(df.lagnavne(URL["geodanmark_wfs"], "WFS"), "soe")
        if valgt["soe"] is None:
            print("  Bemærk: intet sølag fundet i GeoDanmark - klassen vand bliver tom.")
    if valgt["orto_cir"] is None:
        navne = df.lagnavne(URL["orto_wms"], "WMS")
        valgt["orto_cir"] = find_lag(navne, "cir", foretraek=())
        if valgt["orto_cir"] is None:
            print("  Bemærk: intet CIR-lag fundet - bruger RGB og ExG (svagere).")
    try:   # ortofotoets årgang: nyeste årgang blandt tjenestens årgangslag
        import re
        aar = [int(m) for n in df.lagnavne(URL["orto_wms"], "WMS")
               for m in re.findall(r"geodanmark_(\d{4})_", n)]
        valgt["orto_aar"] = (str(max(aar)) + " (nyeste i tjenesten)") if aar else None
    except Exception:
        valgt["orto_aar"] = None
    return valgt


def test_forbindelse(df):
    print("Tester Datafordeleren ...\n")
    for navn, url, service, filtre in [
        ("Matriklen2 WFS", URL["matrikel_wfs"], "WFS", ("jordstykke",)),
        ("GeoDanmark WFS", URL["geodanmark_wfs"], "WFS", ("bygning", "soe")),
        ("DHM WCS", URL["dhm_wcs"], "WCS", ("",)),
        ("Ortofoto forår WMS", URL["orto_wms"], "WMS", ("cir", "orto")),
    ]:
        try:
            navne = df.lagnavne(url, service)
            relevante = [n for n in navne if any(f in n.lower() for f in filtre)]
            print(f"OK  {navne_fmt(navn)} {len(navne)} lag. Relevante:")
            for n in relevante[:25]:
                print(f"      {n}")
        except Exception as e:
            print(f"FEJL {navn}: {e}")
    print("\nFelter i matrikellaget (første objekt):")
    try:
        r = df.get(URL["matrikel_wfs"], {
            "SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature",
            "TYPENAMES": LAG["matrikel"], "COUNT": 1})
        _tjek_ogc_fejl(r)
        print("   ", list(_laes_vektor(r.content).columns))
    except Exception as e:
        print(f"FEJL: {e}")


def navne_fmt(navn):
    return f"{navn}:".ljust(22)


# =============================================================================
# INDTASTNING (når scriptet startes uden tilvalg)
# =============================================================================
def indtastning():
    print(f"arealdaekke.py v{VERSION} - arealfordeling for én ejendom\n")
    print("Hvad vil du gøre?")
    print("  1  Kør en ejendom ud fra BFE-nummer (står på OIS.dk)")
    print("  2  Kør en matrikel ud fra ejerlavskode og matrikelnummer")
    print("  g  Genberegn Excel fra en rettet GeoPackage-fil")
    print("  t  Test forbindelsen")
    valg = (input("Vælg [Enter = 1]: ").strip().lower() or "1")
    if valg == "g":
        sti = input("Sti til den rettede fil (..._arealdaekke.gpkg): ").strip().strip('"')
        ud = genberegn(sti)
        if sys.platform.startswith("win"):
            try:
                os.startfile(os.path.dirname(os.path.abspath(ud)))
            except OSError:
                pass
        return

    apikey = os.environ.get("DATAFORDELER_APIKEY")
    if not apikey:
        import getpass
        apikey = getpass.getpass("API-nøgle til Datafordeleren (vises ikke): ").strip()
    df = Datafordeler(apikey, P["timeout_s"])
    if valg == "t":
        test_forbindelse(df)
        return
    if valg == "1":
        tekst = input("BFE-nummer (flere til samme opgørelse adskilles med komma): ")
        numre = [n.strip() for n in tekst.split(",") if n.strip()]
        if not numre or not all(n.isdigit() for n in numre):
            sys.exit("BFE-nummeret skal være et tal.")
        standard_id = "BFE_" + "_".join(numre)
        liste_fn = lambda aid: [{"id": aid, "bfe": n} for n in numre]
    elif valg == "2":
        ejerlav = input("Ejerlavskode (tal, ikke ejerlavets navn): ").strip()
        if not ejerlav.isdigit():
            sys.exit("Ejerlavskoden skal være et tal. Brug BFE-nummer (valg 1), "
                     "hvis du kun har ejerlavets navn.")
        nr_tekst = input("Matrikelnummer (flere i samme ejerlav adskilles med komma): ")
        numre = [n.strip() for n in nr_tekst.split(",") if n.strip()]
        if not numre:
            sys.exit("Intet matrikelnummer angivet.")
        standard_id = f"{ejerlav}_{'_'.join(numre)}"
        liste_fn = lambda aid: [{"id": aid, "ejerlav": ejerlav, "matrikelnr": n}
                                for n in numre]
    else:
        sys.exit("Ukendt valg. Skriv 1, 2, g eller t.")
    areal_id = input(f"Navn på resultatet [Enter = {standard_id}]: ").strip() or standard_id

    args = argparse.Namespace(ud="resultater", ndvi_otsu=False, gem_mellemlag=True,
                              bygninger=None, kalibreringspunkter=None)
    arealer = arealer_fra_matrikler(df, liste_fn(areal_id))
    print()
    koer_alle(df, arealer, args, None)
    if sys.platform.startswith("win"):
        try:
            mappe = os.path.join(args.ud, str(areal_id))
            os.startfile(os.path.abspath(mappe if os.path.isdir(mappe) else args.ud))
        except OSError:
            pass


def koer_alle(df, arealer, args, lokale_bygninger):
    print(f"arealdaekke.py v{VERSION}")
    valgte_lag = vaelg_lag(df, lokale_bygninger)
    print(f"  Lag: bygning={valgte_lag['bygning']}, ortofoto="
          f"{valgte_lag['orto_cir'] or valgte_lag['orto_rgb']}")
    samlet = []
    for areal_id, geom, meta in arealer:
        if geom is None:
            print(f"  FEJL ved {areal_id}: {meta['fejl']}")
            samlet.append({"id": areal_id, "fejl": meta["fejl"]})
            continue
        try:
            samlet.append(koer_areal(df, areal_id, geom, meta, args, valgte_lag,
                                     lokale_bygninger))
        except Exception as e:
            print(f"  FEJL ved {areal_id}: {e}")
            samlet.append({"id": areal_id, "fejl": str(e)})
    if len(samlet) > 1:
        os.makedirs(args.ud, exist_ok=True)
        pd.DataFrame(samlet).to_excel(
            os.path.join(args.ud, f"samlet_arealer_v{VERSION.replace('.', '_')}.xlsx"), index=False)
    print(f"\nFærdig. Resultater i: {os.path.abspath(args.ud)}")


# =============================================================================
def main():
    if len(sys.argv) == 1:
        indtastning()
        return
    ap = argparse.ArgumentParser(description="Arealfordeling pr. ejendom fra åbne danske data.")
    ap.add_argument("--apikey", default=os.environ.get("DATAFORDELER_APIKEY"))
    ap.add_argument("--test-forbindelse", action="store_true")
    ap.add_argument("--genberegn", help="Lav Excel ud fra en rettet ..._arealdaekke.gpkg")
    ap.add_argument("--ejerlav")
    ap.add_argument("--matrikelnr")
    ap.add_argument("--bfe", help="BFE-nummer; flere adskilt med komma giver én opgørelse hver")
    ap.add_argument("--matrikelliste", help="CSV med id;bfe eller id;ejerlav;matrikelnr")
    ap.add_argument("--polygoner", help="Vektorfil med arealer (gpkg, shp, geojson)")
    ap.add_argument("--id-felt", default="id")
    ap.add_argument("--bygninger", help="Lokal bygningsfil i stedet for WFS")
    ap.add_argument("--ud", default="resultater")
    ap.add_argument("--ndvi-otsu", action="store_true")
    ap.add_argument("--gem-mellemlag", action="store_true")
    ap.add_argument("--polygoniser", action="store_true",
                    help="(ingen virkning fra v5.0; polygoner laves altid)")
    ap.add_argument("--kalibreringspunkter",
                    help="Punktfil med feltet manuel_klasse (1 bygning, 4 græs, 5 befæstet, 6 vand)")
    args = ap.parse_args()

    if args.genberegn:
        genberegn(args.genberegn)
        return
    df = Datafordeler(args.apikey, P["timeout_s"])
    if args.test_forbindelse:
        test_forbindelse(df)
        return

    lokale_bygninger = None
    if args.bygninger:
        lokale_bygninger = gpd.read_file(args.bygninger)
        lokale_bygninger = (lokale_bygninger.set_crs(CRS) if lokale_bygninger.crs is None
                            else lokale_bygninger.to_crs(CRS))

    if args.polygoner:
        arealer = arealer_fra_polygoner(args.polygoner, args.id_felt)
    elif args.matrikelliste:
        arealer = arealer_fra_matrikler(df, laes_matrikelliste(args.matrikelliste))
    elif args.bfe:
        arealer = arealer_fra_matrikler(
            df, [{"id": f"BFE_{n.strip()}", "bfe": n.strip()}
                 for n in args.bfe.split(",") if n.strip()])
    elif args.ejerlav and args.matrikelnr:
        arealer = arealer_fra_matrikler(df, [{"id": f"{args.ejerlav}_{args.matrikelnr}",
                                              "ejerlav": args.ejerlav,
                                              "matrikelnr": args.matrikelnr}])
    else:
        ap.error("Angiv --bfe, --polygoner, --matrikelliste, --ejerlav og --matrikelnr, "
                 "eller --genberegn")
    koer_alle(df, arealer, args, lokale_bygninger)


if __name__ == "__main__":
    main()
