# -*- coding: utf-8 -*-
"""Versionsnummer, parametre, tjenester, lagnavne, klasser og farver.

Alle værdier i P skrives i loggen og i Excel, så kørsler kan genskabes.
Beregningen er den samme som i arealdaekke_v5_9.py (kommandolinjeudgaven).
"""

VERSION = "6.0"                 # arealdækkets beregning (filnavne <id>_v6_0_...)
VERSION_FIL = VERSION.replace(".", "_")
SCRIPT_NAVN = f"arealdaekke_qgis v{VERSION}"
PLUGIN_VERSION = "6.1.1"          # plugin'et som helhed (metadata.txt)
CRS = "EPSG:25832"
EPSG = 25832
CRS_URN = "urn:ogc:def:crs:EPSG::25832"

# =============================================================================
# PARAMETRE - ret her (eller i QGIS under "Avancerede parametre")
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

# Lagnavne. None = find automatisk via GetCapabilities. Kør "Test forbindelsen"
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
KLASSE_FARVER = {   # RGB (harmoniseret med lagkagediagrammet)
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
GRUPPER = [("Bebygget", (1,)), ("Befæstet", (5,)), ("Grønt", (4, 7)), ("Natur", (8, 3, 6))]
GRUPPER_V51 = [("Bebygget", (1,)), ("Befæstet", (5,)), ("Grønt", (4, 7)), ("Natur", (2, 3, 6))]
GRUPPER_V50 = [("Bebygget", (1,)), ("Befæstet", (5,)), ("Grønt", (4, 3)), ("Natur", (2, 6))]
NATUR_KODER = (8, 2, 3)
LAASTE_KODER = (1, 6)        # følger altid GeoDanmark
NATUR_NAVNE = {2: "Træer", 3: "Krat og trægrupper"}
# Manuelle klasser fra ældre kalibreringspunkter omsættes (v1-v4.5)
GAMLE_KODER = {11: 4, 12: 5, 14: 1, 13: 4, 8: 4, 7: 0, 9: 0, 10: 0}

KILDE = ("Indeholder data fra Klimadatastyrelsen (Matriklen, GeoDanmark, Danmarks "
         "Højdemodel, GeoDanmark Ortofoto forår).")
