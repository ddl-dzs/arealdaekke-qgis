# -*- coding: utf-8 -*-
"""Terrænscreening på konstruerede terrænmodeller (intet netværk)."""

import os
import sys

import numpy as np
import pytest
from shapely.geometry import Point, box

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from arealdaekke import geo, terraen  # noqa: E402

N = 120
GRID = geo.Grid(0, N, 1.0, N, N)                 # række r -> y = N - r - 0,5
PLADS = box(5, 5, N - 5, N - 5)


def _terraen():
    rr, cc = np.mgrid[0:N, 0:N].astype(float)
    z = 10.0 - 0.01 * cc                      # svagt fald mod øst (1 %)
    # skål: centrum (x=40, y=80), radius 10 m, 0,5 m dyb
    d = np.hypot(cc + 0.5 - 40, (N - rr - 0.5) - 80)
    z -= np.where(d < 10, 0.5 * (1 - (d / 10) ** 2), 0)
    # sydvendt skrænt: falder 2 m over 5 m mod syd (rækker 80-85), x 20-100
    sydkant = (cc >= 20) & (cc < 100)
    z -= np.where(sydkant, np.clip(rr - 80, 0, 5) / 5 * 2.0, 0)
    # nordvendt skrænt: stiger mod syd (rækker 100-105), x 60-110
    nord = (cc >= 60) & (cc < 110)
    z += np.where(nord, np.clip(rr - 100, 0, 5) / 5 * 2.0, 0)
    return z


def test_fyld_lille_lavning():
    z = np.array([[5, 5, 5, 5], [5, 3, 4, 5], [5, 4, 3, 5], [5, 5, 5, 4.5]], float)
    f, feps = terraen.fyld(z)
    assert f[1, 1] == pytest.approx(4.5) and f[2, 2] == pytest.approx(4.5)
    assert (feps >= f - 1e-9).all()


def test_eksposition():
    rr, cc = np.mgrid[0:20, 0:20].astype(float)
    hael, ekspo = terraen.haeldning_eksposition(10 - rr * 0.5, 1.0)   # falder mod syd
    assert ekspo[10, 10] == pytest.approx(180, abs=1)
    assert hael[10, 10] == pytest.approx(26.6, abs=0.5)
    _, ekspo = terraen.haeldning_eksposition(10 - cc * 0.5, 1.0)      # falder mod øst
    assert ekspo[10, 10] == pytest.approx(90, abs=1)


def test_screening_finder_lavning_skraent_og_fugtighed():
    t = terraen.screening_fra_dtm(_terraen(), GRID, PLADS, [])
    # skålen (konstruktionen giver også et lukket bassin mellem de to skrænter: korrekt)
    skaal = [x for x in t["lavninger"] if x["geometry"].distance(Point(40, 80)) == 0]
    assert len(skaal) == 1
    lv = skaal[0]
    assert lv["max_dybde_m"] == pytest.approx(0.4, abs=0.12)   # 0,5 m minus fald til østkanten
    assert lv["geometry"].distance(Point(40, 80)) == 0
    assert 150 < lv["areal_m2"] < 400
    # kun den sydvendte skrænt (y ca. 35-40), ikke den nordvendte (y ca. 15-20)
    assert len(t["skraenter"]) == 1
    sk = t["skraenter"][0]
    assert sk["eksposition_grader"] == pytest.approx(180, abs=10)
    assert 34 < sk["geometry"].centroid.y < 41
    # lavningen er relativt fugtig
    fugtig = [f["geometry"] for f in t["fugtighed"] if f["klasse"] == "Relativt fugtig"]
    assert any(g.distance(Point(40, 80)) < 5 for g in fugtig)


def test_skygge_fra_traeer_fjerner_skraent():
    krat = [{"kode": 3, "geometry": box(0, 30, N, 45)}]
    t = terraen.screening_fra_dtm(_terraen(), GRID, PLADS, krat)
    assert t["skraenter"] == []


def test_punkter_uden_noegle():
    p = terraen.punkter(None, PLADS)
    assert [x["Punkt"] for x in p] == ["Lavninger", "Fugtighedsindeks", "Sydvendte skrænter"]
