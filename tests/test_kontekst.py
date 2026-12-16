# -*- coding: utf-8 -*-
"""Tests af Naturkontekst og trædesten med konstruerede situationer (intet netværk)."""

import os
import sys

import numpy as np
import pytest
from shapely.geometry import LineString, Point, box

HER = os.path.dirname(__file__)
sys.path.insert(0, os.path.dirname(HER))

from arealdaekke import geo, gpkg, kontekst, ledelinjer as led  # noqa: E402
from arealdaekke.kontekst_parametre import K  # noqa: E402

PLADS = box(0, 0, 200, 100)
AREAL = [{"kode": 4, "geometry": box(0, 0, 200, 100).difference(box(80, 30, 120, 70))},
         {"kode": 1, "geometry": box(80, 30, 120, 70)}]


def hab(kat, g, navn="x"):
    return {"kategori": kat, "navn": navn, "kilde": "test", "geometry": g}


def linje(typ, *pkt):
    g = LineString(pkt)
    return {"type": typ, "kilde": "test", "laengde_m": g.length, "geometry": g}


def test_retning():
    assert kontekst.retning(Point(0, 0), Point(0, 10)) == "N"
    assert kontekst.retning(Point(0, 0), Point(10, -10)) == "SØ"
    assert kontekst.retning(Point(0, 0), Point(-10, 0)) == "V"


def test_naermeste_og_buffere():
    h = [hab("Sø og vandhul", Point(100, 400).buffer(10), "Sø"),
         hab("Sø og vandhul", Point(100, 800).buffer(10), "Sø")]
    rk = {r["Habitattype"]: r for r in kontekst.naermeste_habitater(PLADS, h)}
    s = rk["Sø og vandhul"]
    assert s["Nærmeste (m)"] == 290 and s["Retning"] == "N"
    assert (s["Antal ≤ 250 m"], s["Antal ≤ 500 m"], s["Antal ≤ 1000 m"]) == (0, 1, 2)
    assert rk["Overdrev og hede"]["Nærmeste (m)"] is None


def test_traedesten_adskilte_grupper():
    # To vandhuller 900 m fra hinanden på hver sin side af pladsen: for langt for
    # padder (1000 m er rækkevidden, men grupperingen bruger afstand mellem dem)
    h = [hab("Sø og vandhul", Point(-400, 50).buffer(10)),
         hab("Sø og vandhul", Point(700, 50).buffer(10)),
         hab("Overdrev og hede", Point(100, 250).buffer(20))]
    rk, forb = kontekst.traedesten(PLADS, h, [])
    padder = next(r for r in rk if r["Artsgruppe"] == "Padder")
    assert padder["Adskilte grupper pladsen kan forbinde"] == 2
    assert "Høj" in padder["Vurdering"]
    bier = next(r for r in rk if r["Artsgruppe"].startswith("Små"))
    assert bier["Adskilte grupper pladsen kan forbinde"] == 1
    krat = next(r for r in rk if r["Artsgruppe"].startswith("Pindsvin"))
    assert krat["Adskilte grupper pladsen kan forbinde"] == 0
    assert sum(1 for f in forb if f["artsgruppe"] == "Padder") == 2


def test_forslag_hul_ved_pladsen():
    # Hæk stopper 40 m før en anden hæk; hullet ligger lige uden for skellet
    l = [linje("Hæk, læhegn eller trærække", (-300, 110), (-20, 110)),
         linje("Hæk, læhegn eller trærække", (20, 110), (300, 110))]
    f = kontekst.forslag_huller(PLADS, l, [])
    assert len(f) == 1 and f[0]["laengde_m"] == pytest.approx(40, abs=0.1)


def test_forslag_gennem_pladsen_undgaar_bygning():
    l = [linje("Hæk, læhegn eller trærække", (-200, 50), (0, 50)),
         linje("Hæk, læhegn eller trærække", (200, 50), (400, 50))]
    f = kontekst.forslag_gennem_pladsen(PLADS, AREAL, l, [])
    assert len(f) == 1
    assert not f[0]["geometry"].intersects(box(81, 31, 119, 69))
    assert f[0]["laengde_m"] >= 200


def test_forslag_skel_mod_skov():
    skov = [hab("Skov og større krat", box(0, 110, 200, 300))]
    f = kontekst.forslag_skel(PLADS, AREAL, [], skov)
    assert f and max(x["laengde_m"] for x in f) >= 150


def test_hegn_fra_raster():
    g = geo.Grid(0, 200, 0.8, 250, 250)
    ndsm = np.zeros(g.shape, np.float32)
    ndvi = np.full(g.shape, 0.3, np.float32)
    ndsm[100:105, 20:230] = 3.0                  # hæk ca. 4 m bred, 168 m lang
    ndsm[150:240, 150:240] = 8.0                 # skov 72 x 72 m
    ved = led.vedplanter_maske(ndsm, ndvi, np.zeros(g.shape, bool), K)
    flade, linje_ = led.del_flade_og_linje(ved, g.a, K)
    linjer = led.skelet_til_linjer(led.skelet(linje_), g, K["hegn_min_laengde_m"], 1.0)
    assert len(linjer) == 1 and linjer[0].length == pytest.approx(166, abs=6)
    assert flade.sum() * g.a ** 2 == pytest.approx(72 * 72, rel=0.1)


def test_koer_kontekst_skriver_filer(tmp_path):
    from shapely.geometry import mapping  # noqa: F401
    sti = str(tmp_path / "CAMP_v6_0_arealdaekke.gpkg")
    gpkg.skriv_gpkg(sti, [dict(a, klasse="", areal_m2=0) for a in AREAL], None, PLADS, {})

    class FalskMP:
        def wfs_hent(self, url, lag, bbox=None):
            if lag.endswith("bes_naturtyper"):
                return [{"Natyp_navn": "Sø", "geometry": Point(100, 400).buffer(15)},
                        {"Natyp_navn": "Overdrev", "geometry": box(-300, 0, -200, 100)}]
            if lag.endswith("diger_2022"):
                return [{"Digetypebeskrivelse": "Skeldige",
                         "geometry": LineString([(-200, 50), (0, 50)])}]
            return []

    f = kontekst.koer_kontekst(sti, mp=FalskMP(), log=lambda *_: None)
    assert os.path.basename(f["xlsx"]) == "CAMP_naturkontekst_v1_4.xlsx"
    lag = geo.lagnavne_i_fil(f["gpkg"])
    for navn in ("habitater", "ledelinjer", "buffere", "matrikel", "bindinger_linjer"):
        assert navn in lag, navn
    from openpyxl import load_workbook
    wb = load_workbook(f["xlsx"])
    assert wb.sheetnames[:4] == ["Trædestensmatrix", "Terræn på arealet",
                                 "Nærmeste habitater", "Trædesten pr. artsgruppe"]
    # uden nøgle: terrænpunkterne står, men er ikke beregnet
    assert "API-nøgle" in wb["Terræn på arealet"].cell(row=4, column=2).value


def test_hegn_med_traegruppe_og_sidegrene_er_et_hegn():
    # Et læhegn med en trægruppe (25 x 25 m: for bred til en hæk, for lille til skov)
    # og små udløbere skal give ét sammenhængende hegn, ikke stumper.
    g = geo.Grid(0, 200, 0.8, 250, 250)
    ndsm = np.zeros(g.shape, np.float32)
    ndvi = np.full(g.shape, 0.3, np.float32)
    ndsm[100:107, 20:230] = 4.0                  # hegn ca. 5,6 m bredt, 168 m langt
    ndsm[88:119, 110:141] = 9.0                  # trægruppe midt i hegnet
    for c in range(30, 220, 15):                 # buskede udløbere (sporer)
        ndsm[107:112, c:c + 3] = 2.0
    ved = led.vedplanter_maske(ndsm, ndvi, np.zeros(g.shape, bool), K)
    flade, linje_ = led.del_flade_og_linje(ved, g.a, K)
    linjer = led.skelet_til_linjer(led.skelet(linje_), g, K["hegn_min_laengde_m"], 1.0,
                                   K["hegn_spore_max_m"])
    assert len(linjer) == 1, [round(l.length) for l in linjer]
    assert linjer[0].length == pytest.approx(166, abs=10)


def test_hegn_paa_pladsen_er_ikke_ledelinjer():
    # Hækken stikker ind over skellet: kun stykket udenfor er landskabets ledelinje
    hegn = [LineString([(-100, 50), (150, 50)])]
    l = kontekst.saml_ledelinjer({}, {}, hegn, [], PLADS.buffer(1000), PLADS)
    assert len(l) == 1 and l[0]["geometry"].length == pytest.approx(101, abs=1)
    # og hække helt inde på pladsen giver ingen "luk hul"-forslag
    inde = [linje("Hæk, læhegn eller trærække", (20, 20), (60, 20)),
            linje("Hæk, læhegn eller trærække", (90, 20), (150, 20))]
    assert kontekst.forslag_huller(PLADS, inde, [], AREAL) == []


def test_rute_over_eksisterende_beplantning_foreslaas_ikke():
    l = [linje("Hæk, læhegn eller trærække", (-200, 50), (0, 50)),
         linje("Hæk, læhegn eller trærække", (200, 50), (400, 50))]
    # Krat langs hele sydskellet og op ad begge gavle: forbindelsen findes allerede
    krat = box(0, 0, 200, 8).union(box(0, 0, 8, 60)).union(box(192, 0, 200, 60))
    areal = [{"kode": 3, "geometry": krat},
             {"kode": 4, "geometry": PLADS.difference(krat).difference(box(80, 30, 120, 70))},
             {"kode": 1, "geometry": box(80, 30, 120, 70)}]
    f = kontekst.forslag_gennem_pladsen(PLADS, areal, l, [])
    assert sum(x["laengde_m"] for x in f) < 20, [x["laengde_m"] for x in f]


def test_traedestensmatrix():
    hab_ = [hab("Overdrev og hede", box(-600, 0, -500, 100)),       # 500 m væk
            hab("Skov og større krat", box(0, 120, 200, 300)),       # 20 m væk
            hab("Skov og større krat", box(0, -400, 200, -200))]     # 200 m væk, modsat
    led_ = [linje("Hæk, læhegn eller trærække", (-200, 50), (0, 50))]
    m = kontekst.traedestensmatrix(PLADS, AREAL, hab_, led_)
    r = {x["Levestedstype"].split(" (")[0].split(",")[0]: x for x in m}
    assert r["Tørt"]["Status i omgivelserne (forslag)"] == "Kun 300 m – 1 km"
    assert r["Tørt"]["Kort afstand (≤ 300 m)"] == "Ingen registreret"
    assert r["Tørt"]["Nærmeste"] == "500 m mod V"
    assert r["Skov"]["Status i omgivelserne (forslag)"] == "Findes ≤ 300 m"
    # To skovstykker på hver side, 320 m fra hinanden: adskilte inden for 300 m
    assert "2 adskilte grupper" in r["Skov"]["Kort afstand (≤ 300 m)"]
    assert r["Vand"]["Status i omgivelserne (forslag)"] == "Mangler ≤ 1 km"
    assert r["Ledelinjer"]["Status i omgivelserne (forslag)"] == "Findes ved skellet"
    assert r["Tørt"]["På pladsen i dag"].startswith("1,84 ha græs")


def test_forslag_uden_for_matriklen_er_til_orientering():
    # Hul helt på naboens areal, hul der går 10 m ind på pladsen, og et skelforslag
    f = [{"type": "Luk hul i ledelinje", "laengde_m": 40, "forbinder": "a", "artsgrupper": "",
          "begrundelse": "Hul.", "geometry": LineString([(-20, 110), (20, 110)])},
         {"type": "Luk hul i ledelinje", "laengde_m": 30, "forbinder": "b", "artsgrupper": "",
          "begrundelse": "Hul.", "geometry": LineString([(50, 120), (50, 90)])},
         {"type": "Beplant skel", "laengde_m": 50, "forbinder": "c", "artsgrupper": "",
          "begrundelse": "Skel.", "geometry": LineString([(0, 0), (50, 0)])}]
    paa, uden = kontekst.opdel_efter_matrikel(f, PLADS)
    assert [x["type"] for x in uden] == ["Hul uden for matriklen"]
    assert [x["forbinder"] for x in paa] == ["b", "c"]
    assert paa[0]["laengde_m"] == pytest.approx(10.5, abs=0.6)
    assert "fortsætter 20 m uden for" in paa[0]["begrundelse"]
