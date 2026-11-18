# -*- coding: utf-8 -*-
"""Regressionstest: QGIS-udgaven skal give samme resultat som arealdaekke_v5_9.py
(kommandolinjeudgaven) på den syntetiske ejendom.

Kræver geopandas >= 1.0, rasterio og pyogrio (kun til referencen); springes over,
hvis de mangler. Kør fx med:  .venv-ref/bin/python -m pytest tests/test_mod_v5_9.py
"""

import argparse
import importlib.util
import os
import sys

import numpy as np
import pytest

HER = os.path.dirname(__file__)
sys.path.insert(0, HER)
sys.path.insert(0, os.path.dirname(HER))

gpd = pytest.importorskip("geopandas")
pytest.importorskip("rasterio")
pytest.importorskip("pyogrio")
if not hasattr(gpd.GeoSeries, "union_all"):
    pytest.skip("referencen kræver geopandas >= 1.0", allow_module_level=True)

import syntetisk  # noqa: E402
from osgeo import gdal  # noqa: E402


def _reference():
    spec = importlib.util.spec_from_file_location(
        "arealdaekke_v5_9", os.path.join(HER, "reference", "arealdaekke_v5_9.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def koersler(tmp_path_factory):
    ud = tmp_path_factory.mktemp("sammenligning")
    # Reference (v5.9)
    ref = _reference()
    df_ref = ref.Datafordeler("x", 30)
    df_ref.s = syntetisk.FalskSession()
    args = argparse.Namespace(ud=str(ud / "ref"), ndvi_otsu=False, gem_mellemlag=False,
                              bygninger=None, kalibreringspunkter=None)
    ref.koer_alle(df_ref, ref.arealer_fra_matrikler(df_ref, [{"id": "SYN", "bfe": "999"}]),
                  args, None)
    # Ny (QGIS-udgaven)
    from arealdaekke import datafordeler as dfm, koersel
    df = dfm.Datafordeler("x", http_get=syntetisk.http_get)
    _, filer = koersel.koer_alle(df, koersel.arealer_fra_matrikler(
        df, [{"id": "SYN", "bfe": "999"}]), koersel.Valg(ud=str(ud / "ny")))
    stamme_ref = os.path.join(ud, "ref", "SYN", "SYN_v5_9")
    return stamme_ref, filer["SYN"]


def test_klassekort_er_identisk(koersler):
    stamme_ref, ny = koersler
    a = gdal.Open(stamme_ref + "_arealdaekke.tif").ReadAsArray()
    b = gdal.Open(ny["tif"]).ReadAsArray()
    assert a.shape == b.shape
    assert np.array_equal(a, b)


def _arealer(sti, lag):
    g = gpd.read_file(sti, layer=lag)
    return g.assign(a=g.area).groupby("kode")["a"].sum().round(2).to_dict(), len(g)


@pytest.mark.parametrize("lag", ["arealdaekke", "natur"])
def test_polygoner_samme_arealer(koersler, lag):
    stamme_ref, ny = koersler
    a, na = _arealer(stamme_ref + "_arealdaekke.gpkg", lag)
    b, nb = _arealer(ny["gpkg"], lag)
    assert na == nb
    assert a.keys() == b.keys()
    for k in a:
        assert b[k] == pytest.approx(a[k], abs=0.05), k


def test_excel_samme_tal(koersler):
    from openpyxl import load_workbook
    stamme_ref, ny = koersler
    ws_a = load_workbook(stamme_ref + "_arealer.xlsx")["Klasser"]
    ws_b = load_workbook(ny["xlsx"])["Klasser"]
    va = [[c.value for c in r] for r in ws_a.iter_rows()]
    vb = [[c.value for c in r] for r in ws_b.iter_rows()]
    assert va == vb
    fa = [[c.value for c in r] for r in load_workbook(stamme_ref + "_arealer.xlsx")
          ["Arealfordeling"].iter_rows(min_row=3, max_row=30)]
    fb = [[c.value for c in r] for r in load_workbook(ny["xlsx"])
          ["Arealfordeling"].iter_rows(min_row=3, max_row=30)]
    assert fa == fb
