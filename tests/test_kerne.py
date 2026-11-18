# -*- coding: utf-8 -*-
"""Hurtige enhedstests af beregningsmodulerne (ingen QGIS, intet netværk)."""

import os
import sys

import numpy as np
import pytest
import shapely
from shapely.geometry import Polygon, box

HER = os.path.dirname(__file__)
sys.path.insert(0, HER)
sys.path.insert(0, os.path.dirname(HER))

from arealdaekke import datafordeler as dfm  # noqa: E402
from arealdaekke import geo, gpkg, koersel, vektor  # noqa: E402
from arealdaekke.fejl import ArealdaekkeFejl  # noqa: E402
from arealdaekke.parametre import P  # noqa: E402


def test_grid_og_rasterisering():
    g = geo.lav_grid((0.1, 0.1, 10.0, 8.0), 0.4, 0.0)
    assert (g.c, g.f) == (0.0, 8.0) and g.shape == (20, 25)
    m = geo.rasteriser([box(0, 0, 4, 4)], g)
    assert m.sum() == 100                       # 4 x 4 m = 10 x 10 celler
    assert g.rowcol(0.1, 7.9) == (0, 0)


def test_polygoniser_daekker_hele_arealet():
    g = geo.lav_grid((0, 0, 20, 20), 0.4, 0)
    k = np.full(g.shape, 4, np.uint8)
    k[10:30, 5:25] = 5
    maske = geo.rasteriser([box(0, 0, 20, 20)], g)
    pa = vektor.polygoniser(k, maske, g, {4: "Græs", 5: "Befæstet"}, P)
    assert sum(r["geometry"].area for r in pa) == pytest.approx(400, abs=0.5)
    assert {r["kode"] for r in pa} == {4, 5}


def test_indsaet_vektorflader_uden_huller_og_overlap():
    matrikel = box(0, 0, 30, 30)
    pa = [{"kode": 4, "geometry": box(0, 0, 30, 15)}, {"kode": 5, "geometry": box(0, 15, 30, 30)}]
    byg = Polygon([(2, 2), (12, 2.3), (12, 10), (2, 10)])
    trae = shapely.Point(20, 20).buffer(5, 24)
    ud = vektor.indsaet_vektorflader(pa, matrikel, [(1, [byg]), (6, []), (8, [trae])])
    assert sum(r["geometry"].area for r in ud) == pytest.approx(900, abs=1e-6)
    assert shapely.union_all([r["geometry"] for r in ud]).area == pytest.approx(900, abs=1e-6)
    assert {r["kode"] for r in ud} == {1, 4, 5, 8}
    assert sum(r["geometry"].area for r in ud if r["kode"] == 1) == pytest.approx(byg.area)


def test_liste_fra_tekst():
    assert koersel.liste_fra_tekst(bfe="12, 34")[0] == "BFE_12_34"
    aid, liste = koersel.liste_fra_tekst(ejerlav="2000551", matrikelnumre="7a,7b")
    assert aid == "2000551_7a_7b" and len(liste) == 2
    with pytest.raises(ArealdaekkeFejl):
        koersel.liste_fra_tekst(bfe="12x")
    with pytest.raises(ArealdaekkeFejl):
        koersel.liste_fra_tekst(ejerlav="Vejby By")


def test_matrikelliste(tmp_path):
    f = tmp_path / "liste.csv"
    f.write_text("id;bfe;ejerlav;matrikelnr\nA;111;;\nB;;2000;3c\nB;;2000;3d\n",
                 encoding="utf-8-sig")
    liste = koersel.laes_matrikelliste(str(f))
    assert liste[0] == {"id": "A", "bfe": "111"}
    assert [p.get("matrikelnr") for p in liste[1:]] == ["3c", "3d"]


def test_filter_xml():
    x = dfm._filter([("ejerlavskode", "12", True), ("matrikelnummer", "7a", False)])
    assert 'matchCase="false"' in x and "<fes:And>" in x


def test_api_noegle_kraeves():
    with pytest.raises(ArealdaekkeFejl):
        dfm.Datafordeler("")


def test_ny_fil_naar_filen_er_laast(tmp_path, monkeypatch):
    """Windows låser en GeoPackage, der er åben i QGIS: filen tømmes i stedet."""
    sti = str(tmp_path / "x.gpkg")
    gpkg.skriv_gpkg(sti, [{"kode": 4, "klasse": "Græs", "areal_m2": 1.0,
                           "geometry": box(0, 0, 1, 1)}], None, box(0, 0, 1, 1), {"a": 1})
    monkeypatch.setattr(gpkg.os, "remove", lambda p: (_ for _ in ()).throw(PermissionError()))
    gpkg.skriv_gpkg(sti, None, None, box(0, 0, 2, 2), {"b": 2})
    assert "arealdaekke" not in geo.lagnavne_i_fil(sti)
    assert gpkg.laes_om_opgoerelsen(sti) == {"b": "2"}
