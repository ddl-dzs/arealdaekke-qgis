# -*- coding: utf-8 -*-
"""Parametre for "Naturkontekst og trædesten": habitattyper, artsgrupper med
rækkevidde, trædestenshabitater og regler for ledelinjer og forslag.

Rækkevidderne er VEJLEDENDE størrelsesordener for spredning/fouragering mellem
levesteder og bør justeres efter faglig vurdering. Alle værdier skrives i Excel
("Om analysen"), så en kørsel kan genskabes. Ingen imports.
"""

KONTEKST_VERSION = "1.1"
KONTEKST_VERSION_FIL = KONTEKST_VERSION.replace(".", "_")

MILJOEPORTAL_WFS = "https://arealeditering-dist-geo.miljoeportal.dk/geoserver/wfs"
MP_LAG = {
    "naturtyper": "dai:bes_naturtyper",        # §3-naturtyper (felt Natyp_navn)
    "vandloeb": "dai:bes_vandloeb",            # §3-vandløb (linjer)
    "diger": "dai:bes_sten_jorddiger_2022",    # beskyttede sten- og jorddiger (linjer)
    "habitat": "dai:habitat_omr",              # Natura 2000: habitatområder
    "fugle": "dai:fugle_bes_omr",              # Natura 2000: fuglebeskyttelsesområder
    "ramsar": "dai:ramsar_omr",
    "fredning": "dai:fredede_omr",
    "soe_linje": "dai:soe_bes_linjer",         # søbeskyttelseslinje (område)
    "aa_linje": "dai:aa_bes_linjer",           # å-beskyttelseslinje (område)
    "skov_linje": "dai:skovbyggelinjer",       # skovbyggelinje (område)
}
# GeoDanmark (Datafordeleren). None = find automatisk ud fra søgeordet.
GD_LAG = {"skov": None, "soe": None, "vandloeb": None}
GD_SOEGEORD = {"skov": "skov", "soe": "soe", "vandloeb": "vandloebsmidte"}

K = {
    "buffere_m": [250, 500, 1000],
    "analyse_afstand_m": 1000,     # data hentes og vurderes inden for dette fra skel
    # Hække, læhegn, trærækker og skovbryn fundet i højdemodel og ortofoto
    "linje_oploesning_m": 0.8,     # celle i landskabsanalysen (grovere end arealdækket)
    "hegn_min_hoejde": 1.5,        # vedplanter mindst så høje (m)
    "hegn_ndvi_min": 0.05,         # og mindst denne NDVI (bladløse vedplanter i forårsfoto)
    "hegn_max_bredde_m": 15.0,     # bredere = skov/krat (flade), smallere = linje
    "hegn_min_laengde_m": 25.0,
    "hegn_spore_max_m": 12.0,        # sidegrene i skelettet kortere end dette fjernes    # kortere linjestykker ignoreres
    "skov_min_areal_m2": 5000.0,   # sammenhængende vedplanter = skov/krat (habitat)
    "linje_udglatning_m": 1.5,
    # Forslag til nye ledelinjer
    "hul_max_m": 60.0,             # huller i ledelinjer op til dette foreslås lukket
    "naer_skel_m": 30.0,           # ledelinjer/habitater så tæt på skel "rammer pladsen"
    "indgang_samle_m": 30.0,       # indgange tættere end dette slås sammen
    "skel_forslag_min_m": 20.0,    # mindste skelstrækning, der foreslås beplantet
    "skel_vedplante_bredde_m": 5.0,  # skelzone uden vedplanter i arealdækket = mulighed
    # Omkostning pr. arealdække-klasse for ruter gennem pladsen (lav = let at plante)
    "rute_omkostning": {1: None, 6: 25.0, 5: 15.0, 4: 2.0, 7: 1.0, 3: 1.0, 8: 1.0},
    "rute_skel_faktor": 0.6,       # ruter langs skel (inden for 6 m) foretrækkes
    "rute_oploesning_m": 1.0,
}

# Habitattyper (kilder). "Natyp" er §3-typer fra Miljøportalen.
HABITATER = {
    "Overdrev og hede": {"natyp": ("Overdrev", "Hede"),
                         "farve": (214, 170, 60)},
    "Eng, mose og strandeng": {"natyp": ("Eng", "Mose", "Strandeng"),
                               "farve": (120, 170, 190)},
    "Sø og vandhul": {"natyp": ("Sø",), "geodanmark": "soe",
                      "farve": (40, 110, 200)},
    "Skov og større krat": {"geodanmark": "skov", "fra_hoejdemodel": True,
                            "farve": (40, 90, 40)},
}

LEDELINJER = {
    "Hæk, læhegn eller trærække": (60, 140, 40),
    "Skovbryn": (30, 80, 30),
    "Sten- eller jorddige": (140, 100, 60),
    "Vandløb": (40, 110, 200),
}

# Artsgrupper: rækkevidde (m), kildehabitater, betydning af ledelinjer og
# trædestenshabitater/tiltag på pladsen.
ARTSGRUPPER = [
    {"navn": "Små solitære bier og jordlevende insekter", "raekkevidde_m": 300,
     "kilder": ("Overdrev og hede", "Eng, mose og strandeng"), "ledelinjer": False,
     "traedesten": ["Blomsterrige zoner og sen/udskudt klipning af græs",
                    "Bar, sandet og solbeskinnet jord (redepladser)"]},
    {"navn": "Større vilde bier og dagsommerfugle", "raekkevidde_m": 1000,
     "kilder": ("Overdrev og hede", "Eng, mose og strandeng", "Skov og større krat"),
     "ledelinjer": True,
     "traedesten": ["Blomsterrige zoner og sen/udskudt klipning af græs",
                    "Værtsplanter for sommerfugle (fx tjørn, slåen, brændenælder i hjørner)",
                    "Læ fra hække og krat"]},
    {"navn": "Padder", "raekkevidde_m": 1000,
     "kilder": ("Sø og vandhul",), "ledelinjer": True,
     "traedesten": ["Vandhul uden fisk, med lavvandede, solbeskinnede bredder",
                    "Sten-, kvas- og faunabunker (skjul og overvintring)",
                    "Uklippede kanter og krat mellem vand og skjul"]},
    {"navn": "Pindsvin og småfugle i krat", "raekkevidde_m": 1000,
     "kilder": ("Skov og større krat",), "ledelinjer": True,
     "traedesten": ["Hæk, læhegn eller krat af hjemmehørende buske",
                    "Faunapassager i hegn (ca. 13 x 13 cm)",
                    "Kvas- og bladbunker"]},
    {"navn": "Flagermus", "raekkevidde_m": 1000,
     "kilder": ("Skov og større krat", "Sø og vandhul"), "ledelinjer": True,
     "traedesten": ["Bevar store og gamle træer (huller og sprækker)",
                    "Flagermuskasser",
                    "Mørke korridorer langs hække og træer (afskærmet eller dæmpet lys)",
                    "Hæk eller trærække som ledelinje"]},
]

FORSLAG_FARVE = (230, 120, 0)
