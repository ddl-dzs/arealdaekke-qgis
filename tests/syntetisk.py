# -*- coding: utf-8 -*-
"""Syntetisk ejendom og en falsk Datafordeler, så hele kæden kan testes uden
API-nøgle og netværk. Svarer på de samme forespørgsler som de rigtige tjenester
(GetCapabilities, GetFeature, GetCoverage, GetMap) ud fra parametrene.

Scenen (EPSG:25832, matrikel 60 x 50 m med nederste venstre hjørne i X0, Y0):
  - bygning 16 x 10 m
  - sø (cirkel, r = 4 m)
  - befæstet indkørsel (NDVI negativ, grå)
  - to store træer (kuppel 9-10 m, r = 6 m) og et lille træ (r = 2 m)
  - hæk 1 m bred, 2 m høj
  - krat 12 x 10 m, 2 m højt
  - resten græs
"""

import json
import uuid

import numpy as np
from osgeo import gdal

gdal.UseExceptions()

X0, Y0 = 600000.0, 6200000.0
MATRIKEL = [(X0, Y0), (X0 + 60, Y0), (X0 + 60, Y0 + 50), (X0, Y0 + 50), (X0, Y0)]
BYGNING = [(X0 + 5, Y0 + 30), (X0 + 21, Y0 + 30), (X0 + 21, Y0 + 40), (X0 + 5, Y0 + 40),
           (X0 + 5, Y0 + 30)]
SOE_C, SOE_R = (X0 + 48, Y0 + 40), 4.0
TRAEER = [((X0 + 35, Y0 + 15), 6.0, 10.0), ((X0 + 46, Y0 + 14), 6.0, 9.0),
          ((X0 + 10, Y0 + 10), 2.0, 5.0)]
HAEK = (X0 + 2, Y0 + 2, X0 + 3, Y0 + 25)          # minx, miny, maxx, maxy
KRAT = (X0 + 30, Y0 + 30, X0 + 42, Y0 + 40)
INDKOERSEL = (X0 + 22, Y0 + 30, X0 + 28, Y0 + 50)


def _cirkel_ring(c, r, n=64):
    t = np.linspace(0, 2 * np.pi, n + 1)
    return [(c[0] + r * np.cos(a), c[1] + r * np.sin(a)) for a in t]


def _geojson(features):
    return json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": p, "geometry": {"type": "Polygon", "coordinates": [ring]}}
        for p, ring in features]}).encode()


def _koord(bbox, w, h):
    minx, miny, maxx, maxy = bbox
    rx, ry = (maxx - minx) / w, (maxy - miny) / h
    x = minx + (np.arange(w) + 0.5) * rx
    y = maxy - (np.arange(h) + 0.5) * ry
    return np.meshgrid(x, y)


def _i_boks(X, Y, b):
    return (X >= b[0]) & (X < b[2]) & (Y >= b[1]) & (Y < b[3])


def scene(bbox, w, h):
    """Returnerer (dtm, dsm, nir, roed, groen, blaa) på det ønskede grid."""
    X, Y = _koord(bbox, w, h)
    dtm = (20.0 + 0.01 * (X - X0) + 0.005 * (Y - Y0)).astype(np.float32)
    nh = np.zeros_like(dtm)
    byg = _i_boks(X, Y, (BYGNING[0][0], BYGNING[0][1], BYGNING[2][0], BYGNING[2][1]))
    nh[byg] = 6.0
    vedplante = np.zeros(X.shape, dtype=bool)
    for c, r, top in TRAEER:
        d = np.hypot(X - c[0], Y - c[1])
        kuppel = np.where(d < r, top * np.sqrt(np.clip(1 - (d / r) ** 2, 0, 1)) + 0.5, 0)
        kuppel[d >= r] = 0
        nh = np.maximum(nh, kuppel)
        vedplante |= d < r
    haek = _i_boks(X, Y, HAEK)
    nh[haek] = np.maximum(nh[haek], 2.0)
    krat = _i_boks(X, Y, KRAT)
    nh[krat] = np.maximum(nh[krat], 2.0)
    vedplante |= haek | krat
    dsm = dtm + nh
    soe = np.hypot(X - SOE_C[0], Y - SOE_C[1]) < SOE_R
    vej = _i_boks(X, Y, INDKOERSEL)
    # Farver: græs (grønt, NIR højt), vedplanter (NIR meget højt), befæstet (gråt),
    # tag (gråt), vand (mørkt, NIR lavt)
    nir = np.full(X.shape, 170.0)
    roed = np.full(X.shape, 90.0)
    groen = np.full(X.shape, 130.0)
    blaa = np.full(X.shape, 80.0)
    for maske, (n_, r_, g_, b_) in [(vej, (95, 120, 120, 125)), (byg, (100, 115, 112, 118)),
                                    (soe, (30, 50, 60, 80)), (vedplante, (200, 60, 110, 60))]:
        nir[maske], roed[maske], groen[maske], blaa[maske] = n_, r_, g_, b_
    rng = np.random.default_rng(0)
    stoej = lambda a: np.clip(a + rng.normal(0, 2, a.shape), 0, 255).astype(np.uint8)
    return dtm, dsm.astype(np.float32), stoej(nir), stoej(roed), stoej(groen), stoej(blaa)


def _tif(arr, bbox):
    h, w = arr.shape
    sti = f"/vsimem/s_{uuid.uuid4().hex}.tif"
    ds = gdal.GetDriverByName("GTiff").Create(sti, w, h, 1, gdal.GDT_Float32)
    ds.SetGeoTransform((bbox[0], (bbox[2] - bbox[0]) / w, 0, bbox[3], 0, -(bbox[3] - bbox[1]) / h))
    from osgeo import osr
    s = osr.SpatialReference()
    s.ImportFromEPSG(25832)
    ds.SetProjection(s.ExportToWkt())
    ds.GetRasterBand(1).WriteArray(arr)
    ds.GetRasterBand(1).SetNoDataValue(-9999)
    ds = None
    return _laes_og_slet(sti)


def _png(baand):
    h, w = baand[0].shape
    mem = gdal.GetDriverByName("MEM").Create("", w, h, 3, gdal.GDT_Byte)
    for i, b in enumerate(baand, 1):
        mem.GetRasterBand(i).WriteArray(b)
    sti = f"/vsimem/s_{uuid.uuid4().hex}.png"
    gdal.GetDriverByName("PNG").CreateCopy(sti, mem)
    return _laes_og_slet(sti)


def _laes_og_slet(sti):
    f = gdal.VSIFOpenL(sti, "rb")
    gdal.VSIFSeekL(f, 0, 2)
    n = gdal.VSIFTellL(f)
    gdal.VSIFSeekL(f, 0, 0)
    data = gdal.VSIFReadL(1, n, f)
    gdal.VSIFCloseL(f)
    gdal.Unlink(sti)
    return bytes(data)


class FalskSvar:
    def __init__(self, content, ctype="application/xml", status=200):
        self.status_code, self.content = status, content
        self.headers = {"Content-Type": ctype}

    @property
    def text(self):
        return self.content.decode("utf-8", "replace")


WFS_CAPS = b"""<?xml version="1.0"?><wfs:WFS_Capabilities xmlns:wfs="http://www.opengis.net/wfs/2.0">
<FeatureTypeList><FeatureType><Name>geodkv_v001:bygning_current</Name></FeatureType>
<FeatureType><Name>geodkv_v001:soe_current</Name></FeatureType>
<FeatureType><Name>mat:Jordstykke_Gaeldende</Name></FeatureType></FeatureTypeList>
</wfs:WFS_Capabilities>"""
WMS_CAPS = b"""<?xml version="1.0"?><WMS_Capabilities><Capability><Layer><Name>orto_foraar</Name>
<Layer><Name>orto_foraar_cir</Name></Layer><Layer><Name>geodanmark_2024_12_5cm</Name></Layer>
<Layer><Name>geodanmark_2025_12_5cm_cir</Name></Layer></Layer></Capability></WMS_Capabilities>"""
WCS_CAPS = b"""<?xml version="1.0"?><WCS_Capabilities><ContentMetadata>
<CoverageOfferingBrief><name>dhm_terraen</name></CoverageOfferingBrief>
<CoverageOfferingBrief><name>dhm_overflade</name></CoverageOfferingBrief>
</ContentMetadata></WCS_Capabilities>"""


def http_get(url, params, timeout=None):
    """Falsk Datafordeler: (url, params) -> svar. Kræver apikey som den rigtige."""
    p = {k.upper(): v for k, v in params.items()}
    if not p.get("APIKEY") and not str(p.get("TYPENAMES", "")).startswith("dai:"):
        return FalskSvar(b"Unauthorized", status=401)
    req = p.get("REQUEST")
    if req == "GetCapabilities":
        return FalskSvar({"WFS": WFS_CAPS, "WMS": WMS_CAPS, "WCS": WCS_CAPS}[p["SERVICE"]])
    if req == "GetFeature":
        typ = p["TYPENAMES"]
        if p.get("STARTINDEX", 0):
            return FalskSvar(_geojson([]), "application/json")
        if "Jordstykke" in typ:
            if "COUNT" in p and p["COUNT"] == 1 and "FILTER" not in p:
                pass
            props = {"ejerlavskode": 1234, "matrikelnummer": "7a",
                     "samletFastEjendomLokalId": 999, "registreretAreal": 3000}
            return FalskSvar(_geojson([(props, MATRIKEL)]), "application/json")
        if typ == "dai:bes_naturtyper":     # Miljøportalen: §3-overdrev og -sø
            return FalskSvar(_geojson([
                ({"Natyp_navn": "Overdrev"}, [(X0 - 300, Y0), (X0 - 200, Y0), (X0 - 200, Y0 + 60),
                                              (X0 - 300, Y0 + 60), (X0 - 300, Y0)]),
                ({"Natyp_navn": "Sø"}, _cirkel_ring((X0 + 400, Y0 + 25), 12))]),
                "application/json")
        if typ == "dai:bes_sten_jorddiger_2022":
            return FalskSvar(json.dumps({"type": "FeatureCollection", "features": [
                {"type": "Feature", "properties": {"Digetypebeskrivelse": "Skeldige"},
                 "geometry": {"type": "LineString",
                              "coordinates": [[X0 - 200, Y0 + 25], [X0 - 15, Y0 + 25]]}}]}).encode(),
                "application/json")
        if typ.startswith("dai:"):
            return FalskSvar(_geojson([]), "application/json")
        if "bygning" in typ:
            return FalskSvar(_geojson([({"id": 1}, BYGNING)]), "application/json")
        if "soe" in typ:
            return FalskSvar(_geojson([({"id": 1}, _cirkel_ring(SOE_C, SOE_R))]), "application/json")
        return FalskSvar(_geojson([]), "application/json")
    if req == "GetCoverage":
        bbox = [float(v) for v in p["BBOX"].split(",")]
        w, h = int(p["WIDTH"]), int(p["HEIGHT"])
        dtm, dsm, *_ = scene(bbox, w, h)
        return FalskSvar(_tif(dtm if p["COVERAGE"] == "dhm_terraen" else dsm, bbox), "image/tiff")
    if req == "GetMap":
        bbox = [float(v) for v in p["BBOX"].split(",")]
        w, h = int(p["WIDTH"]), int(p["HEIGHT"])
        _, _, nir, roed, groen, blaa = scene(bbox, w, h)
        baand = (nir, roed, groen) if p["LAYERS"].endswith("cir") else (roed, groen, blaa)
        return FalskSvar(_png(baand), "image/png")
    return FalskSvar(b"<ExceptionReport>ukendt</ExceptionReport>")


class FalskSession:
    """requests.Session-erstatning til referencescriptet (v5.9)."""

    def get(self, url, params=None, timeout=None):
        return http_get(url, params or {}, timeout)
