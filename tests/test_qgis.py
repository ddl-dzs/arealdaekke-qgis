# -*- coding: utf-8 -*-
"""Integrationstest i en headless QGIS: Processing-værktøjerne køres som i QGIS
(prepare -> process -> postProcess), med den falske Datafordeler.

Springes over uden QGIS' Python-bindinger. Kør:  QT_QPA_PLATFORM=offscreen
python3 -m pytest tests/test_qgis.py   (med den Python, QGIS bruger)
"""

import os
import sqlite3
import sys

import pytest

HER = os.path.dirname(__file__)
sys.path.insert(0, HER)
sys.path.insert(0, os.path.dirname(HER))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

qgis_core = pytest.importorskip("qgis.core")
from qgis.core import QgsApplication, QgsProject, QgsVectorLayer  # noqa: E402

import syntetisk  # noqa: E402


@pytest.fixture(scope="module")
def qgis_app():
    for sti in ("/usr/share/qgis/python/plugins",):
        if os.path.isdir(sti) and sti not in sys.path:
            sys.path.append(sti)
    app = QgsApplication([], False)
    app.initQgis()
    from processing.core.Processing import Processing
    Processing.initialize()
    from arealdaekke.provider import ArealdaekkeProvider
    prov = ArealdaekkeProvider()
    QgsApplication.processingRegistry().addProvider(prov)
    yield app
    QgsApplication.processingRegistry().removeProvider(prov)


@pytest.fixture
def falsk_net(monkeypatch):
    from arealdaekke import datafordeler
    monkeypatch.setattr(datafordeler, "requests_get", syntetisk.http_get)
    monkeypatch.setenv("DATAFORDELER_APIKEY", "falsk")


def _koer(alg, params):
    import processing
    from qgis.core import QgsProcessingFeedback
    return processing.run(alg, params, feedback=QgsProcessingFeedback())


def test_algoritmer_registreret(qgis_app):
    reg = QgsApplication.processingRegistry()
    for a in ("arealdaekke:arealdaekke", "arealdaekke:genberegn",
              "arealdaekke:test_forbindelse", "arealdaekke:naturkontekst"):
        alg = reg.algorithmById(a)
        assert alg is not None, a
        # Nøglen må ikke være en parameter: QGIS logger alle parametre i klartekst.
        navne = [p.name().upper() for p in alg.parameterDefinitions()]
        assert not any("KEY" in n or "NOEGLE" in n for n in navne), (a, navne)


def test_arealdaekke_og_genberegn(qgis_app, falsk_net, tmp_path):
    ud = str(tmp_path / "res")
    res = _koer("arealdaekke:arealdaekke", {"BFE": "999", "NAVN": "SYN", "UD": ud,
                                            "GEM_MELLEMLAG": False})
    assert res["ANTAL"] == 1
    gpkg = res["GPKG"]
    assert os.path.exists(gpkg) and os.path.exists(res["XLSX"])

    # Lagene ligger i projektet i en gruppe, med farver fra filen
    gruppe = QgsProject.instance().layerTreeRoot().findGroup("SYN (arealdække v6.0)")
    assert gruppe is not None
    navne = [l.name() for l in gruppe.findLayers()]
    assert navne[:2] == ["centrum", "matrikel"] and "arealdaekke" in navne
    lag = [l.layer() for l in gruppe.findLayers() if l.name() == "arealdaekke"][0]
    assert lag.renderer().type() == "categorizedSymbol"
    assert lag.editorWidgetSetup(lag.fields().indexOf("kode")).type() == "ValueMap"

    # Kør igen: de gamle lag erstattes (filen overskrives, også mens den er åben)
    _koer("arealdaekke:arealdaekke", {"BFE": "999", "NAVN": "SYN", "UD": ud,
                                      "GEM_MELLEMLAG": False})
    assert len(QgsProject.instance().layerTreeRoot().findGroups()) == 1
    assert len(QgsProject.instance().mapLayersByName("arealdaekke")) == 1

    # Ret i QGIS: et græsareal tegnes som naturorienteret, og en hæk bliver krat
    lag = QgsProject.instance().mapLayersByName("arealdaekke")[0]
    graes = next(f for f in lag.getFeatures() if f["kode"] == 4)
    nat = QgsProject.instance().mapLayersByName("naturorienteret")[0]
    from qgis.core import QgsFeature, QgsGeometry
    x0, y0 = syntetisk.X0, syntetisk.Y0
    f = QgsFeature(nat.fields())
    f.setGeometry(QgsGeometry.fromWkt(
        f"POLYGON(({x0+5} {y0+42},{x0+20} {y0+42},{x0+20} {y0+48},{x0+5} {y0+48},{x0+5} {y0+42}))"))
    f["beskrivelse"] = "test"
    nat.startEditing()
    nat.addFeature(f)
    # Ugemte rettelser stopper genberegningen
    from qgis.core import QgsProcessingException
    with pytest.raises(QgsProcessingException):
        _koer("arealdaekke:genberegn", {"GPKG": gpkg})
    assert nat.commitChanges()
    haek = next(f for f in lag.getFeatures() if f["kode"] == 7)
    lag.startEditing()
    lag.changeAttributeValue(haek.id(), lag.fields().indexOf("kode"), 3)
    assert lag.commitChanges()
    assert graes.geometry().area() > 90

    res2 = _koer("arealdaekke:genberegn", {"GPKG": gpkg})
    from openpyxl import load_workbook
    ws = load_workbook(res2["XLSX"])["Arealfordeling"]
    vaerdier = {ws.cell(row=r, column=1).value: ws.cell(row=r, column=3).value
                for r in range(17, 30)}
    assert vaerdier["Naturorienteret græs (indtegnet i QGIS)"] == 90
    assert ws["B9"].value.endswith("-B3-C25")          # Grønt minus ekstensiv/naturorienteret
    con = sqlite3.connect(gpkg)
    n = con.execute("SELECT count(*) FROM layer_styles WHERE f_table_name='arealdaekke'").fetchone()
    con.close()
    assert n[0] == 1


def test_polygonlag_som_input(qgis_app, falsk_net, tmp_path):
    x0, y0 = syntetisk.X0, syntetisk.Y0
    vl = QgsVectorLayer("Polygon?crs=EPSG:25832&field=navn:string", "egne", "memory")
    from qgis.core import QgsFeature, QgsGeometry
    for navn, dx in (("A", 0), ("B", 30)):
        f = QgsFeature(vl.fields())
        f.setGeometry(QgsGeometry.fromWkt(
            f"POLYGON(({x0+dx} {y0},{x0+dx+30} {y0},{x0+dx+30} {y0+50},{x0+dx} {y0+50},"
            f"{x0+dx} {y0}))"))
        f["navn"] = navn
        vl.dataProvider().addFeature(f)
    res = _koer("arealdaekke:arealdaekke", {"POLYGONER": vl, "ID_FELT": "navn",
                                            "UD": str(tmp_path), "GEM_MELLEMLAG": False,
                                            "INDLAES": False})
    assert res["ANTAL"] == 2
    assert os.path.exists(tmp_path / "samlet_arealer_v6_0.xlsx")
    for navn in ("A", "B"):
        assert os.path.exists(tmp_path / navn / f"{navn}_v6_0_arealer.xlsx")


def test_mangler_noegle(qgis_app, monkeypatch, tmp_path):
    monkeypatch.delenv("DATAFORDELER_APIKEY", raising=False)
    from qgis.core import QgsProcessingException, QgsSettings
    QgsSettings().remove("arealdaekke/datafordeler_apikey")
    with pytest.raises(QgsProcessingException, match="API-nøgle"):
        _koer("arealdaekke:arealdaekke", {"BFE": "999", "UD": str(tmp_path)})


def test_naturkontekst_efter_arealdaekke(qgis_app, falsk_net, tmp_path):
    ud = str(tmp_path / "res")
    res = _koer("arealdaekke:arealdaekke", {"BFE": "999", "NAVN": "CAMP", "UD": ud,
                                            "GEM_MELLEMLAG": False})
    k = _koer("arealdaekke:naturkontekst", {"GPKG": res["GPKG"]})
    assert os.path.basename(k["XLSX"]) == "CAMP_naturkontekst_v1_4.xlsx"
    gruppe = QgsProject.instance().layerTreeRoot().findGroup("CAMP (naturkontekst)")
    assert gruppe is not None
    navne = [l.name() for l in gruppe.findLayers()]
    assert {"habitater", "ledelinjer", "buffere", "matrikel"} <= set(navne)
    hab = [l.layer() for l in gruppe.findLayers() if l.name() == "habitater"][0]
    assert hab.renderer().type() == "categorizedSymbol"
    from openpyxl import load_workbook
    wb = load_workbook(k["XLSX"])
    assert [wb["Terræn på arealet"].cell(row=r, column=1).value for r in (4, 5, 6)] == \
        ["Lavninger", "Fugtighedsindeks", "Sydvendte skrænter"]
    ws = wb["Nærmeste habitater"]
    raekker = {ws.cell(row=r, column=1).value: ws.cell(row=r, column=2).value for r in range(4, 8)}
    assert raekker["Overdrev og hede"] == 200
    assert raekker["Sø og vandhul"] == 0            # søen på selve ejendommen
    # Diget ender 15 m fra skellet: hullet ligger på naboens areal -> til orientering,
    # ikke et forslag til kunden
    hl = [l.layer() for l in gruppe.findLayers() if l.name() == "huller_uden_for_matriklen"]
    assert hl and any(f["type"] == "Hul uden for matriklen" for f in hl[0].getFeatures())
    fl = [l.layer() for l in gruppe.findLayers() if l.name() == "forslag"]
    assert not fl or all(f["type"] != "Luk hul i ledelinje" or f["laengde_m"] >= 3
                         for f in fl[0].getFeatures())
    # Kør igen: lagene erstattes
    _koer("arealdaekke:naturkontekst", {"GPKG": res["GPKG"]})
    assert len(QgsProject.instance().mapLayersByName("habitater")) == 1
