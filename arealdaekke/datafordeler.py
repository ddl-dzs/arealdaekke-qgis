# -*- coding: utf-8 -*-
"""Datafordeleren: WFS (Matriklen2, GeoDanmark), WCS (DHM) og WMS (ortofoto).

Kræver en gratis API-nøgle fra portal.datafordeler.dk. Nøglen sendes som
forespørgselsparameter og skrives aldrig i log eller fejlbeskeder.
"""

import re
import time
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

import numpy as np

from . import geo
from .fejl import ArealdaekkeFejl
from .parametre import CRS, CRS_URN, LAG, P, URL


def _lokal(tag):
    return tag.rsplit("}", 1)[-1]


def _tjek_ogc_fejl(indhold):
    """Datafordeleren kan svare HTTP 200 med en XML-fejl. Fang den."""
    start = indhold[:600].lower()
    if b"exceptionreport" in start or b"serviceexception" in start:
        raise RuntimeError("OGC-fejl: " + indhold[:500].decode("utf-8", "replace"))


class Svar:
    def __init__(self, status, headers, content):
        self.status_code, self.headers, self.content = status, headers, content

    @property
    def text(self):
        return self.content.decode("utf-8", "replace")


def requests_get(url, params, timeout):
    import requests
    r = requests.get(url, params=params, timeout=timeout)
    return Svar(r.status_code, dict(r.headers), r.content)


class Datafordeler:
    """http_get(url, params, timeout) -> Svar kan udskiftes (fx i tests eller med
    QGIS' netværk, så QGIS' proxyindstillinger bruges)."""

    def __init__(self, apikey, timeout=None, http_get=None, afbrudt=None):
        if not apikey:
            raise ArealdaekkeFejl(
                "Mangler API-nøgle til Datafordeleren. Angiv den under Plugins → Arealdække → "
                "Datafordeler-nøgle …, eller sæt miljøvariablen DATAFORDELER_APIKEY.")
        self.apikey = apikey
        self.timeout = timeout or P["timeout_s"]
        self.http_get = http_get or requests_get
        self.afbrudt = afbrudt or (lambda: False)
        self._caps = {}

    def get(self, url, params):
        p = dict(params)
        if self.apikey:
            p["apikey"] = self.apikey
        fejl = None
        for forsoeg in range(3):
            if self.afbrudt():
                from .fejl import Afbrudt
                raise Afbrudt("Afbrudt")
            try:
                r = self.http_get(url, p, self.timeout)
            except Exception as e:      # netværksfejl: prøv igen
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
        _tjek_ogc_fejl(r.content)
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
        """Alle objekter (sidevis) som [{"geometry": shapely, felt: værdi, ...}]."""
        n = P["wfs_antal_pr_side"]
        alle, start = [], 0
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
                    _tjek_ogc_fejl(r.content)
                    break
                except RuntimeError as e:
                    sidste_fejl, r = e, None
            if r is None:
                raise sidste_fejl
            side = geo.laes_vektor_bytes(r.content)
            if not side:
                break
            alle.extend(side)
            if len(side) < n or start > 500_000:
                break
            start += n
        return alle


class AabenTjeneste(Datafordeler):
    """Samme WFS-klient til åbne tjenester uden nøgle (fx Miljøportalen)."""

    def __init__(self, timeout=None, http_get=None, afbrudt=None):
        self.apikey = None
        self.timeout = timeout or P["timeout_s"]
        self.http_get = http_get or requests_get
        self.afbrudt = afbrudt or (lambda: False)
        self._caps = {}


# =============================================================================
# MATRIKLER
# =============================================================================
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
    ikke_case = ' matchCase="false"'      # (ingen backslash i f-udtryk: Python < 3.12)
    dele = "".join(
        f'<fes:PropertyIsEqualTo{"" if case else ikke_case}>'
        f'<fes:ValueReference>{felt}</fes:ValueReference>'
        f'<fes:Literal>{escape(str(vaerdi))}</fes:Literal></fes:PropertyIsEqualTo>'
        for felt, vaerdi, case in betingelser)
    if len(betingelser) > 1:
        dele = f"<fes:And>{dele}</fes:And>"
    return f'<fes:Filter xmlns:fes="http://www.opengis.net/fes/2.0">{dele}</fes:Filter>'


def hent_matrikel(df, ejerlav, matrikelnr):
    filt = _filter([(LAG["matrikel_felt_ejerlav"], ejerlav, True),
                    (LAG["matrikel_felt_nr"], matrikelnr, False)])
    obj = df.wfs_hent(URL["matrikel_wfs"], LAG["matrikel"], filter_xml=filt)
    if not obj:
        raise ArealdaekkeFejl(f"Matrikel {matrikelnr}, ejerlav {ejerlav} blev ikke fundet. "
                              "Tjek ejerlavskoden (tallet, ikke navnet).")
    return obj


def hent_bfe(df, bfe):
    """Alle jordstykker (matrikler), der hører til ejendommen med BFE-nummeret."""
    filt = _filter([(LAG["matrikel_felt_bfe"], bfe, True)])
    obj = df.wfs_hent(URL["matrikel_wfs"], LAG["matrikel"], filter_xml=filt)
    if not obj:
        raise ArealdaekkeFejl(f"BFE-nummer {bfe} blev ikke fundet. Tjek nummeret på OIS.dk.")
    return obj


def _registreret(obj):
    for k, v in obj.items():
        if "registreretareal" in str(k).lower().replace("_", ""):
            return v
    return None


def registreret_areal(objekter):
    vaerdier = []
    for o in objekter:
        try:
            vaerdier.append(float(_registreret(o)))
        except (TypeError, ValueError):
            pass
    return float(sum(vaerdier)) if vaerdier else None


# =============================================================================
# RASTERHENTNING
# =============================================================================
def _fliser(bredde, hoejde, maxpx):
    for r0 in range(0, hoejde, maxpx):
        for c0 in range(0, bredde, maxpx):
            yield r0, c0, min(maxpx, hoejde - r0), min(maxpx, bredde - c0)


def _flise_grid(grid, r0, c0, h, w):
    return geo.Grid(grid.c + c0 * grid.a, grid.f - r0 * grid.a, grid.a, w, h)


def hent_wcs(df, coverage, grid):
    ud = np.full(grid.shape, np.nan, dtype=np.float32)
    for r0, c0, h, w in _fliser(grid.bredde, grid.hoejde, P["max_px_pr_flise"]):
        fg = _flise_grid(grid, r0, c0, h, w)
        r = df.get(URL["dhm_wcs"], {
            "SERVICE": "WCS", "VERSION": "1.0.0", "REQUEST": "GetCoverage",
            "COVERAGE": coverage, "CRS": CRS, "RESPONSE_CRS": CRS,
            "BBOX": ",".join(f"{v:.3f}" for v in fg.bbox),
            "WIDTH": w, "HEIGHT": h, "FORMAT": "GTiff"})
        _tjek_ogc_fejl(r.content)
        ud[r0:r0 + h, c0:c0 + w] = geo.warp_til_grid(r.content, fg)
    return ud


def hent_wms(df, lag, grid):
    ud = np.zeros((3,) + grid.shape, dtype=np.uint8)
    for r0, c0, h, w in _fliser(grid.bredde, grid.hoejde, P["max_px_pr_flise"]):
        fg = _flise_grid(grid, r0, c0, h, w)
        r = df.get(URL["orto_wms"], {
            "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
            "LAYERS": lag, "STYLES": "", "CRS": CRS,
            "BBOX": ",".join(f"{v:.3f}" for v in fg.bbox),
            "WIDTH": w, "HEIGHT": h, "FORMAT": "image/png"})
        ctype = {k.lower(): v for k, v in r.headers.items()}.get("content-type", "")
        if "image" not in ctype:
            raise RuntimeError("WMS svarede ikke med et billede: " + r.text[:300])
        img = geo.billede_rgb(r.content)
        if img.shape[1:] != (h, w):
            raise RuntimeError(f"WMS returnerede {img.shape[2]}x{img.shape[1]}, forventede "
                               f"{w}x{h}. Sænk max_px_pr_flise.")
        ud[:, r0:r0 + h, c0:c0 + w] = img
    return ud


# =============================================================================
# LAGVALG OG FORBINDELSESTEST
# =============================================================================
def vaelg_lag(df, lokale_bygninger, log=print):
    valgt = dict(LAG)
    if valgt["bygning"] is None and lokale_bygninger is None:
        valgt["bygning"] = find_lag(df.lagnavne(URL["geodanmark_wfs"], "WFS"), "bygning")
        if valgt["bygning"] is None:
            raise ArealdaekkeFejl("Fandt intet bygningslag i GeoDanmark WFS. Angiv "
                                  "LAG['bygning'] i parametre.py, eller vælg et lokalt "
                                  "bygningslag.")
    if valgt.get("soe") is None and lokale_bygninger is None:
        valgt["soe"] = find_lag(df.lagnavne(URL["geodanmark_wfs"], "WFS"), "soe")
        if valgt["soe"] is None:
            log("  Bemærk: intet sølag fundet i GeoDanmark - klassen vand bliver tom.")
    if valgt["orto_cir"] is None:
        valgt["orto_cir"] = find_lag(df.lagnavne(URL["orto_wms"], "WMS"), "cir", foretraek=())
        if valgt["orto_cir"] is None:
            log("  Bemærk: intet CIR-lag fundet - bruger RGB og ExG (svagere).")
    try:   # ortofotoets årgang: nyeste årgang blandt tjenestens årgangslag
        aar = [int(m) for n in df.lagnavne(URL["orto_wms"], "WMS")
               for m in re.findall(r"geodanmark_(\d{4})_", n)]
        valgt["orto_aar"] = (str(max(aar)) + " (nyeste i tjenesten)") if aar else None
    except Exception:
        valgt["orto_aar"] = None
    return valgt


def test_forbindelse(df, log=print):
    log("Tester Datafordeleren ...\n")
    ok = True
    for navn, url, service, filtre in [
        ("Matriklen2 WFS", URL["matrikel_wfs"], "WFS", ("jordstykke",)),
        ("GeoDanmark WFS", URL["geodanmark_wfs"], "WFS", ("bygning", "soe")),
        ("DHM WCS", URL["dhm_wcs"], "WCS", ("",)),
        ("Ortofoto forår WMS", URL["orto_wms"], "WMS", ("cir", "orto")),
    ]:
        try:
            navne = df.lagnavne(url, service)
            relevante = [n for n in navne if any(f in n.lower() for f in filtre)]
            log(f"OK   {navn + ':':<22} {len(navne)} lag. Relevante:")
            for n in relevante[:25]:
                log(f"       {n}")
        except Exception as e:
            ok = False
            log(f"FEJL {navn}: {e}")
    log("\nFelter i matrikellaget (første objekt):")
    try:
        r = df.get(URL["matrikel_wfs"], {
            "SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature",
            "TYPENAMES": LAG["matrikel"], "COUNT": 1})
        _tjek_ogc_fejl(r.content)
        obj = geo.laes_vektor_bytes(r.content)
        log("    " + str([k for k in (obj[0] if obj else {}) if k != "geometry"]))
    except Exception as e:
        ok = False
        log(f"FEJL: {e}")
    return ok
