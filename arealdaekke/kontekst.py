# -*- coding: utf-8 -*-
"""Naturkontekst og trædesten for en ejendom (fx en campingplads).

Grundlag for anbefalinger: hvilke habitater ligger nærmest, hvilke artsgrupper kan
pladsen fungere som trædesten for, hvilke ledelinjer rammer pladsen, og hvor kunne nye
ledelinjer skabes eller understøttes. Bygger på arealdækkets GeoPackage (matrikel og
arealdække), Miljøportalen (åben) og, når en API-nøgle er givet, GeoDanmark, Danmarks
Højdemodel og ortofoto fra Datafordeleren (skov, søer, vandløb, hække og læhegn).

Uafhængig af QGIS: log(), trin() og afbrudt() kobles til Processing.
"""

import datetime as dt
import json
import math
import os

import numpy as np
import shapely
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points, unary_union

from . import geo, gpkg, ledelinjer as led, stil, terraen
from . import datafordeler as dfm
from .fejl import Afbrudt, ArealdaekkeFejl
from .kontekst_parametre import (AFSTANDSKLASSER, ARTSGRUPPER, FORSLAG_FARVE, GD_LAG,
                                 GD_SOEGEORD, HABITATER, K, LEVESTEDSTYPER, KONTEKST_VERSION, KONTEKST_VERSION_FIL,
                                 LEDELINJER, MILJOEPORTAL_WFS, MP_LAG)
from .parametre import KILDE, URL, VERSION_FIL

KILDE_MP = ("Indeholder data fra Miljøportalen (Danmarks Arealinformation): §3-naturtyper, "
            "§3-vandløb, beskyttede sten- og jorddiger, Natura 2000, fredninger og "
            "beskyttelseslinjer.")

RETNINGER = ["N", "NØ", "Ø", "SØ", "S", "SV", "V", "NV"]


def _ingen(*_a, **_k):
    return False


def retning(fra, til):
    """Kompasretning fra punkt fra til punkt til (8 retninger)."""
    vinkel = math.degrees(math.atan2(til.x - fra.x, til.y - fra.y)) % 360
    return RETNINGER[int((vinkel + 22.5) // 45) % 8]


def _flader(g):
    return [d for d in getattr(g, "geoms", [g]) if d.geom_type == "Polygon" and d.area > 0] \
        if g is not None and not g.is_empty else []


def _linjer(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type in ("LineString",):
        return [g]
    return [d for d in getattr(g, "geoms", []) if d.geom_type == "LineString" and d.length > 0]


# =============================================================================
# INDLÆSNING AF AREALDÆKKET
# =============================================================================
def laes_arealdaekke(sti):
    """(id, matrikel-geometri, arealdække-rækker) fra arealdækkets GeoPackage."""
    sti = str(sti).strip().strip('"')
    if not os.path.exists(sti):
        raise ArealdaekkeFejl(f"Filen findes ikke: {sti}")
    lag = geo.lagnavne_i_fil(sti)
    if "matrikel" not in lag:
        raise ArealdaekkeFejl(f"{os.path.basename(sti)} har ikke laget matrikel. Brug "
                              "GeoPackage-filen fra 'Arealdække pr. ejendom'.")
    plads = unary_union([o["geometry"] for o in geo.laes_vektorfil(sti, "matrikel")
                         if o.get("geometry") is not None])
    areal = []
    if "arealdaekke" in lag:
        areal = [o for o in geo.laes_vektorfil(sti, "arealdaekke")
                 if o.get("geometry") is not None and o.get("kode") is not None]
        for o in areal:
            o["kode"] = int(o["kode"])
    navn = os.path.basename(sti)
    for endelse in ("_arealdaekke.gpkg", ".gpkg"):
        if navn.endswith(endelse):
            navn = navn[: -len(endelse)]
            break
    navn = navn.replace(f"_v{VERSION_FIL}", "")
    return navn, plads, areal


# =============================================================================
# DATA
# =============================================================================
def hent_miljoeportal(mp, bbox, log=print):
    ud = {}
    for noegle, lag in MP_LAG.items():
        try:
            ud[noegle] = mp.wfs_hent(MILJOEPORTAL_WFS, lag, bbox=bbox)
        except Afbrudt:
            raise
        except Exception as e:
            log(f"  Bemærk: {lag} kunne ikke hentes fra Miljøportalen ({e}).")
            ud[noegle] = []
    log("  Miljøportalen: " + ", ".join(f"{k} {len(v)}" for k, v in ud.items()))
    return ud


def hent_geodanmark(df, bbox, log=print):
    """Skov, søer og vandløb fra GeoDanmark. Lagnavne findes automatisk."""
    ud = {}
    navne = df.lagnavne(URL["geodanmark_wfs"], "WFS")
    for noegle, soegeord in GD_SOEGEORD.items():
        lag = GD_LAG.get(noegle) or dfm.find_lag(navne, soegeord)
        if not lag:
            log(f"  Bemærk: intet GeoDanmark-lag med '{soegeord}' fundet.")
            ud[noegle] = []
            continue
        ud[noegle] = df.wfs_hent(URL["geodanmark_wfs"], lag, bbox=bbox)
        log(f"  GeoDanmark {lag}: {len(ud[noegle])}")
    return ud


def find_hegn(df, valgte_lag, zone, log=print, afbrudt=_ingen):
    """Hække, læhegn, trærækker (linjer) og skov/krat (flader) i zonen ud fra højdemodel
    og ortofoto. Returnerer (linjer, flader)."""
    from . import klassifikation as kl
    res = K["linje_oploesning_m"]
    grid = geo.lav_grid(zone.bounds, res, 0.0)
    log(f"  Højdemodel og ortofoto: {grid.bredde} x {grid.hoejde} celler à {res} m")
    byg = [o["geometry"] for o in df.wfs_hent(URL["geodanmark_wfs"], valgte_lag["bygning"],
                                               bbox=grid.bbox)
           if o.get("geometry") is not None]
    if afbrudt():
        raise Afbrudt("Afbrudt")
    dtm = dfm.hent_wcs(df, valgte_lag["dtm"], grid)
    dsm = dfm.hent_wcs(df, valgte_lag["dsm"], grid)
    if afbrudt():
        raise Afbrudt("Afbrudt")
    cir = dfm.hent_wms(df, valgte_lag["orto_cir"], grid)
    ndvi = kl.ndvi_fra_cir(cir)
    ndsm = np.clip(np.nan_to_num(dsm - dtm, nan=0.0), 0, None)
    zone_maske = geo.rasteriser([zone], grid)
    ved = led.vedplanter_maske(ndsm, ndvi, geo.rasteriser(byg, grid), K) & zone_maske
    flade, linje = led.del_flade_og_linje(ved, res, K)
    linjer = led.skelet_til_linjer(led.skelet(linje), grid, K["hegn_min_laengde_m"],
                                   K["linje_udglatning_m"], K["hegn_spore_max_m"])
    flader = [g for g, v in geo.polygoniser_raster(flade.astype(np.uint8), flade, grid) if v == 1]
    flader = [f.simplify(K["linje_udglatning_m"]) for f in flader]
    log(f"  Fundet: {len(linjer)} hække/læhegn/trærækker, {len(flader)} skov- og kratflader")
    return linjer, flader


# =============================================================================
# HABITATER OG LEDELINJER
# =============================================================================
def saml_habitater(mp, gd, flader_hm, zone):
    """Kildehabitater i zonen: [{"kategori", "navn", "kilde", "geometry"}]."""
    ud = []
    natyp_til_kat = {n: kat for kat, d in HABITATER.items() for n in d.get("natyp", ())}
    for o in mp.get("naturtyper", []):
        kat = natyp_til_kat.get(o.get("Natyp_navn"))
        if kat:
            for f in _flader(o["geometry"].intersection(zone)):
                ud.append({"kategori": kat, "navn": o.get("Natyp_navn"),
                           "kilde": "§3 (Miljøportalen)", "geometry": f})
    for kat, d in HABITATER.items():
        gd_noegle = d.get("geodanmark")
        for o in (gd or {}).get(gd_noegle, []) if gd_noegle else []:
            for f in _flader(o["geometry"].intersection(zone)):
                ud.append({"kategori": kat, "navn": gd_noegle.capitalize(),
                           "kilde": "GeoDanmark", "geometry": f})
    for f in flader_hm or []:
        for g in _flader(f.intersection(zone)):
            ud.append({"kategori": "Skov og større krat", "navn": "Vedplanteflade",
                       "kilde": "Højdemodel og ortofoto", "geometry": g})
    return ud


def saml_ledelinjer(mp, gd, hegn, habitater, zone, plads=None):
    """Ledelinjer i zonen: [{"type", "kilde", "laengde_m", "geometry"}]. Hække fundet i
    højdemodellen klippes ved skellet: beplantningen på selve pladsen står i arealdækket
    (Krat og trægrupper, Store træer, Hæk) og er ikke landskabets ledelinjer."""
    ud = []
    inde = plads.buffer(-1.0) if plads is not None else None

    def tilfoej(typ, kilde, g, klip=False):
        g = g.intersection(zone)
        if klip and inde is not None and not inde.is_empty:
            g = g.difference(inde)
        for l in _linjer(g):
            if l.length >= 1:
                ud.append({"type": typ, "kilde": kilde, "laengde_m": round(l.length, 1),
                           "geometry": l})

    for o in mp.get("diger", []):
        tilfoej("Sten- eller jorddige", "Miljøportalen", o["geometry"])
    for o in mp.get("vandloeb", []):
        tilfoej("Vandløb", "§3 (Miljøportalen)", o["geometry"])
    for o in (gd or {}).get("vandloeb", []):
        tilfoej("Vandløb", "GeoDanmark", o["geometry"])
    for l in hegn or []:
        tilfoej("Hæk, læhegn eller trærække", "Højdemodel og ortofoto", l, klip=True)
    skov = [h["geometry"] for h in habitater if h["kategori"] == "Skov og større krat"]
    if skov:
        tilfoej("Skovbryn", "Kant af skov og krat", unary_union(skov).boundary)
    return ud


# =============================================================================
# ANALYSE
# =============================================================================
def naermeste_habitater(plads, habitater):
    """Én række pr. habitattype: nærmeste afstand og retning, antal og areal i buffere."""
    c = plads.centroid
    rk = []
    for kat in HABITATER:
        h = [x for x in habitater if x["kategori"] == kat]
        raekke = {"Habitattype": kat}
        if not h:
            raekke.update({"Nærmeste (m)": None, "Retning": "", "Type": "",
                           "Kilde": "Ingen inden for "
                                    f"{K['analyse_afstand_m']:.0f} m"})
        else:
            afst = [plads.distance(x["geometry"]) for x in h]
            i = int(np.argmin(afst))
            p = nearest_points(plads, h[i]["geometry"])[1]
            raekke.update({"Nærmeste (m)": round(afst[i]),
                           "Retning": "på arealet" if afst[i] == 0 else retning(c, p),
                           "Type": h[i]["navn"], "Kilde": h[i]["kilde"]})
        for b in K["buffere_m"]:
            zone = plads.buffer(b)
            inden = [x for x in h if x["geometry"].intersects(zone)]
            raekke[f"Antal ≤ {b} m"] = len(inden)
            raekke[f"Areal ≤ {b} m (ha)"] = round(
                unary_union([x["geometry"] for x in inden]).intersection(zone).area / 1e4, 2) \
                if inden else 0.0
        rk.append(raekke)
    return rk


# =============================================================================
# TRÆDESTENSMATRIX: levestedstype x afstandsklasse
# =============================================================================
def _dk(x, dec=1):
    return f"{x:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")


KORT_LINJENAVN = {"Hæk, læhegn eller trærække": "hække og læhegn", "Skovbryn": "skovbryn",
                  "Sten- eller jorddige": "diger", "Vandløb": "vandløb"}


def _ha(m2):
    return "< 0,1 ha" if 0 < m2 < 1000 else f"{_dk(m2 / 1e4, 1)} ha"


def _pct(p):
    return "< 0,1 %" if 0 < p < 0.05 else f"{_dk(p, 1)} %"


def _km(m):
    return f"{_dk(m, 0)} m" if m < 1000 else f"{_dk(m / 1000, 1)} km"


def _skel_med_vedplanter(plads, areal):
    """Andel (%) af skellet med vedplanter (arealdækkets kode 3, 7, 8) inden for 5 m."""
    ved = [o["geometry"] for o in (areal or []) if o["kode"] in (3, 7, 8)]
    if not ved:
        return 0
    kant = plads.boundary
    daekket = kant.intersection(unary_union(ved).buffer(K["skel_vedplante_bredde_m"]))
    return round(100 * daekket.length / kant.length) if kant.length else 0


def traedestensmatrix(plads, areal, habitater, ledelinjer):
    """Én række pr. levestedstype: hvad der findes inden for 300 m og 1 km (uden for
    pladsen), på pladsen i dag, en foreslået status og de relevante trædestens-tiltag.
    Status er et forslag ud fra registrene; brugeren retter den i Excel."""
    rk = []
    klasser = [a["afstand_m"] for a in AFSTANDSKLASSER]
    for t in LEVESTEDSTYPER:
        r = {"Levestedstype": t["navn"]}
        er_linjer = not t["habitater"]
        findes = {}
        for a, kl in zip(klasser, AFSTANDSKLASSER):
            ring = plads.buffer(a).difference(plads)
            if er_linjer:
                pr_type = {}
                for l in ledelinjer:
                    x = l["geometry"].intersection(ring).length
                    if x > 0:
                        navn = KORT_LINJENAVN.get(l["type"], l["type"])
                        pr_type[navn] = pr_type.get(navn, 0.0) + x
                lgd = sum(pr_type.values())
                findes[a] = lgd > 0
                r[kl["navn"]] = (f"{_km(lgd)} i alt: " + ", ".join(
                    f"{n} {_km(v)}" for n, v in sorted(pr_type.items(), key=lambda t: -t[1]))
                    if lgd > 0 else "Ingen registreret")
            else:
                h = [x["geometry"] for x in habitater if x["kategori"] in t["habitater"]]
                inden = [g for g in h if g.intersects(ring)]
                if not inden:
                    findes[a] = False
                    r[kl["navn"]] = "Ingen registreret"
                    continue
                findes[a] = True
                ar = unary_union(inden).intersection(ring).area
                grp = len(_klynger([g for g in h if plads.distance(g) <= a], a))
                r[kl["navn"]] = (f"{len(inden)} forekomst{'er' if len(inden) > 1 else ''}, "
                                 f"{_ha(ar)} ({_pct(100 * ar / ring.area)} af zonen)"
                                 + (f"; {grp} adskilte grupper" if grp > 1 else ""))
        # nærmeste
        if er_linjer:
            naer = plads.buffer(K["naer_skel_m"])
            ved_skel = sorted({l["type"] for l in ledelinjer if l["geometry"].intersects(naer)})
            r["Nærmeste"] = ("Ved skellet: " + ", ".join(ved_skel)) if ved_skel else \
                "Ingen ved skellet"
        else:
            h = [x["geometry"] for x in habitater if x["kategori"] in t["habitater"]]
            if h:
                d = [plads.distance(g) for g in h]
                i = int(np.argmin(d))
                r["Nærmeste"] = ("På pladsen" if d[i] == 0 else
                                 f"{_dk(d[i], 0)} m mod "
                                 f"{retning(plads.centroid, nearest_points(plads, h[i])[1])}")
            else:
                r["Nærmeste"] = f"Ingen inden for {_dk(K['analyse_afstand_m'], 0)} m"
        # på pladsen i dag
        dele = []
        ar = sum(o["geometry"].area for o in (areal or []) if o["kode"] in t["paa_pladsen"])
        if t["paa_pladsen"] and ar > 0:
            dele.append(f"{_dk(ar / 1e4, 2)} ha {t['paa_pladsen_tekst']}")
        if t["habitater"]:
            paa = [x for x in habitater if x["kategori"] in t["habitater"]
                   and x["geometry"].intersection(plads).area > 1]
            if paa:
                dele.append("registreret på pladsen: " + ", ".join(
                    sorted({x["navn"] for x in paa})))
        if er_linjer:
            dele.append(f"{_skel_med_vedplanter(plads, areal)} % af skellet har vedplanter")
        r["På pladsen i dag"] = "; ".join(dele) if dele else "Intet registreret"
        # status og vurdering
        kort, mellem = findes[klasser[0]], findes[klasser[-1]]
        if er_linjer:
            status = "Findes ved skellet" if r["Nærmeste"].startswith("Ved") else \
                ("Findes i omgivelserne" if mellem else "Mangler")
            vurd = {"Findes ved skellet": "Ledelinjer rammer pladsen: hæk og krat langs "
                    "skellet kobler pladsen på dem.",
                    "Findes i omgivelserne": "Ledelinjer findes, men rammer ikke pladsen: "
                    "en hæk eller et krat mod dem er det første skridt.",
                    "Mangler": "Ingen ledelinjer i registrene: pladsens egne hække og "
                    "trærækker er områdets struktur."}[status]
        elif kort:
            status = "Findes ≤ 300 m"
            vurd = ("Findes tæt på: pladsen kan supplere og udvide levestedet, også for "
                    "kort-afstandsarter.")
        elif mellem:
            status = "Kun 300 m – 1 km"
            vurd = ("For langt væk for kort-afstandsarterne: en trædesten på pladsen gør "
                    "levestedet tilgængeligt for dem og styrker forbindelsen for "
                    "mellem-afstandsarterne.")
        else:
            status = "Mangler ≤ 1 km"
            vurd = ("Mangler i registrene inden for 1 km: pladsen kan levere det, området "
                    "ikke har (komplementært). Tjek på luftfoto og i felten, før det "
                    "konkluderes.")
        r["Status i omgivelserne (forslag)"] = status
        r["Vurdering (forslag)"] = vurd
        r["Bruges af"] = t["bruges_af"]
        r["Trædesten og tiltag på pladsen"] = t["tiltag"]
        r["Din vurdering"] = ""
        rk.append(r)
    return rk


def _klynger(geoms, afstand):
    """Grupper af geometrier, hvor naboer ligger <= afstand fra hinanden."""
    n = len(geoms)
    par = list(range(n))

    def rod(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a

    if n:
        tree = shapely.STRtree(geoms)
        for i, g in enumerate(geoms):
            for j in tree.query(g, predicate="dwithin", distance=afstand):
                j = int(j)
                if j > i:
                    par[rod(i)] = rod(j)
    grupper = {}
    for i in range(n):
        grupper.setdefault(rod(i), []).append(i)
    return list(grupper.values())


def traedesten(plads, habitater, ledelinjer):
    """Pr. artsgruppe: kildehabitater inden for rækkevidde, adskilte grupper af dem,
    som pladsen kan forbinde, og ledelinjer ved skel. Returnerer (rækker,
    forbindelseslinjer)."""
    naer = plads.buffer(K["naer_skel_m"])
    ved_skel = [l for l in ledelinjer if l["geometry"].intersects(naer)]
    rk, forb = [], []
    for g in ARTSGRUPPER:
        r = g["raekkevidde_m"]
        kilder = [h for h in habitater if h["kategori"] in g["kilder"]
                  and plads.distance(h["geometry"]) <= r]
        geoms = [h["geometry"] for h in kilder]
        grupper = _klynger(geoms, r)
        afst = [plads.distance(x) for x in geoms]
        n = len(grupper)
        if n == 0:
            vurdering = ("Ingen kildehabitater inden for rækkevidde. Lav trædestensværdi; "
                         "tiltag gavner mest lokalt.")
        elif n == 1:
            vurdering = ("Én sammenhængende gruppe af levesteder inden for rækkevidde. "
                         "Pladsen kan udvide og supplere den.")
        else:
            vurdering = (f"Pladsen ligger mellem {n} adskilte grupper af levesteder, som "
                         "ellers ligger for langt fra hinanden. Høj trædestensværdi.")
        linjetyper = sorted({l["type"] for l in ved_skel}) if g["ledelinjer"] else []
        rk.append({
            "Artsgruppe": g["navn"], "Rækkevidde (m)": r,
            "Kildehabitater": ", ".join(g["kilder"]),
            "Antal inden for rækkevidde": len(kilder),
            "Nærmeste (m)": round(min(afst)) if afst else None,
            "Adskilte grupper pladsen kan forbinde": n,
            "Ledelinjer ved skel": (", ".join(linjetyper) if linjetyper else
                                    ("Ingen" if g["ledelinjer"] else "(ikke afgørende)")),
            "Vurdering": vurdering,
            "Relevante trædestenshabitater på pladsen": "; ".join(g["traedesten"])
            if n else "; ".join(g["traedesten"][:1]),
        })
        for grp in grupper:
            nær = unary_union([geoms[i] for i in grp])
            p1, p2 = nearest_points(plads, nær)
            if p1.distance(p2) > 0:
                forb.append({"artsgruppe": g["navn"], "afstand_m": round(p1.distance(p2)),
                             "habitat": ", ".join(sorted({kilder[i]["kategori"] for i in grp})),
                             "geometry": LineString([p1, p2])})
    return rk, forb


# =============================================================================
# FORSLAG TIL NYE LEDELINJER
# =============================================================================
HJAELPER = ("Pindsvin og småfugle i krat, flagermus, større vilde bier og dagsommerfugle, "
            "padder")


def _endepunkter(ledelinjer):
    ud = []
    for i, l in enumerate(ledelinjer):
        if l["type"] in ("Hæk, læhegn eller trærække", "Sten- eller jorddige"):
            g = l["geometry"]
            ud += [(i, Point(g.coords[0])), (i, Point(g.coords[-1]))]
    return ud


def forslag_huller(plads, ledelinjer, habitater, areal=None):
    """Huller i hække og diger ved pladsen, som kan lukkes: hen til en anden ledelinje,
    skov og krat, beplantning på pladsen eller skellet (hvor en ny linje gennem pladsen
    eller langs skellet kan fortsætte)."""
    zone = plads.buffer(K["naer_skel_m"] + K["hul_max_m"])
    maal = [(i, l["geometry"], l["type"]) for i, l in enumerate(ledelinjer)]
    maal += [(-1, h["geometry"], h["kategori"]) for h in habitater
             if h["kategori"] == "Skov og større krat"]
    maal += [(-1, o["geometry"], "beplantning på pladsen") for o in (areal or [])
             if o["kode"] in (3, 7, 8)]
    skel = plads.boundary                  # kun når der ikke er andet at koble på
    ud, set_ = [], []
    inde = plads.buffer(-2.0)
    daekket = _daekket(areal, [])
    for i, p in _endepunkter(ledelinjer):
        if not p.intersects(zone) or p.within(inde):
            continue
        bedst = None
        for j, g, typ in maal:
            if j == i:
                continue
            d = p.distance(g)
            if 3.0 < d <= K["hul_max_m"] and (bedst is None or d < bedst[0]):
                bedst = (d, g, typ)
        if bedst is None:
            d = p.distance(skel)
            if not (3.0 < d <= K["hul_max_m"]):
                continue
            bedst = (d, skel, "pladsens skel")
        linje = LineString(nearest_points(p, bedst[1]))
        if not linje.intersects(plads.buffer(K["naer_skel_m"])):
            continue
        if daekket is not None and linje.difference(daekket).length < 3.0:
            continue                       # hullet er allerede beplantet
        if any(linje.distance(s) < 5 for s in set_):
            continue
        set_.append(linje)
        ud.append({"type": "Luk hul i ledelinje", "laengde_m": round(linje.length, 1),
                   "forbinder": f"{ledelinjer[i]['type']} ↔ {bedst[2]}",
                   "artsgrupper": HJAELPER,
                   "begrundelse": (f"Hul på ca. {linje.length:.0f} m. Lukkes det med hæk "
                                   "eller krat, bliver ledelinjen sammenhængende."),
                   "geometry": linje})
    return ud


def _indgange(plads, ledelinjer, habitater):
    """Steder på skellet, hvor ledelinjer og habitater rammer pladsen."""
    kant = plads.boundary
    naer = plads.buffer(K["naer_skel_m"])
    kand = [(l["geometry"], l["type"]) for l in ledelinjer if l["geometry"].intersects(naer)]
    kand += [(h["geometry"], h["kategori"]) for h in habitater
             if h["geometry"].intersects(naer)]
    ud = []
    for g, typ in kand:
        dele = [g.intersection(kant)] if g.intersects(kant) else []
        punkter = []
        if dele and not dele[0].is_empty:
            punkter = [Point(c) for d in getattr(dele[0], "geoms", [dele[0]])
                       for c in d.coords[:1]]
        if not punkter:
            punkter = [nearest_points(kant, g)[0]]
        for p in punkter:
            if all(p.distance(q) >= K["indgang_samle_m"] for q, _ in ud):
                ud.append((p, typ))
    return ud[:12]


def forslag_gennem_pladsen(plads, areal, ledelinjer, habitater, c=None):
    """Billigste ruter gennem pladsen mellem de steder, hvor ledelinjer og habitater
    rammer skellet (mindste udspændende træ)."""
    indg = _indgange(plads, ledelinjer, habitater)
    if len(indg) < 2 or not areal:
        return []
    res = K["rute_oploesning_m"]
    grid = geo.lav_grid(plads.bounds, res, 2 * res)
    omk = np.full(grid.shape, np.inf, dtype=np.float64)
    for kode, v in K["rute_omkostning"].items():
        if v is None:
            continue
        m = geo.rasteriser([o["geometry"] for o in areal if o["kode"] == kode], grid)
        omk[m] = v
    inde = geo.rasteriser([plads], grid)
    omk[~inde] = np.inf
    skel = geo.rasteriser([plads.boundary.buffer(6.0)], grid) & inde
    omk[skel] *= K["rute_skel_faktor"]
    fri = np.argwhere(np.isfinite(omk))
    if fri.size == 0:
        return []
    celler = []
    for p, _ in indg:
        r, c_ = grid.rowcol(p.x, p.y)
        j = int(np.argmin((fri[:, 0] - r) ** 2 + (fri[:, 1] - c_) ** 2))
        celler.append((int(fri[j, 0]), int(fri[j, 1])))
    d, rute = led.rutenet(omk, celler)
    daekket = _daekket(areal, ledelinjer)
    ud, vist = [], None
    for i, j in led.mst(d):
        celle_sti = rute(i, j)
        linje = led.celler_til_linje(celle_sti, grid, 1.0) if celle_sti else None
        if linje is None:
            continue
        # Kun de stykker af ruten, hvor der ikke allerede er vedplanter eller en
        # ledelinje, er et forslag; resten af ruten findes allerede.
        mangler = linje.difference(daekket) if daekket is not None else linje
        if vist is not None:
            mangler = mangler.difference(vist)
        for stk in _linjer(shapely.line_merge(mangler) if not mangler.is_empty else mangler):
            if stk.length < K["skel_forslag_min_m"]:
                continue
            vist = stk.buffer(3.0) if vist is None else vist.union(stk.buffer(3.0))
            ud.append({"type": "Ny ledelinje gennem pladsen",
                       "laengde_m": round(stk.length, 1),
                       "forbinder": f"{indg[i][1]} ↔ {indg[j][1]}", "artsgrupper": HJAELPER,
                       "begrundelse": ("Mangler i den billigste forbindelse gennem pladsen "
                                       "mellem to steder, hvor ledelinjer eller levesteder "
                                       "rammer skellet. Resten af forbindelsen findes "
                                       "allerede som beplantning. Ruten undgår bygninger "
                                       "og befæstet."),
                       "geometry": stk})
    return ud


def _daekket(areal, ledelinjer):
    """Flade, der allerede har vedplanter (arealdækkets kode 3, 7, 8) eller en ledelinje."""
    g = [o["geometry"].buffer(1.0) for o in (areal or []) if o["kode"] in (3, 7, 8)]
    g += [l["geometry"].buffer(3.0) for l in (ledelinjer or [])]
    return unary_union(g) if g else None


def opdel_efter_matrikel(forslag, plads):
    """(på_pladsen, uden_for): kunden kan kun plante på egen matrikel. Den del af et
    forslag, der ligger på pladsen (mindst K["forslag_min_inde_m"]), bliver et forslag;
    resten står til orientering som hul uden for matriklen (kræver aftale med naboen)."""
    inde = plads.buffer(0.5)
    paa, uden = [], []
    for f in forslag:
        g = f["geometry"]
        del_inde = g.intersection(inde)
        l_inde = del_inde.length
        rest = g.difference(inde)
        if l_inde >= K["forslag_min_inde_m"]:
            stk = _linjer(shapely.line_merge(del_inde) if del_inde.geom_type.startswith("Multi")
                          else del_inde)
            for x in stk:
                if x.length >= 1.0:
                    ny = dict(f, geometry=x, laengde_m=round(x.length, 1))
                    if rest.length >= K["forslag_min_inde_m"]:
                        ny["begrundelse"] = (f["begrundelse"] + f" Hullet fortsætter "
                                             f"{rest.length:.0f} m uden for matriklen.")
                    paa.append(ny)
        if rest.length >= K["forslag_min_inde_m"] and l_inde < K["forslag_min_inde_m"]:
            uden.append({"type": "Hul uden for matriklen", "laengde_m": round(g.length, 1),
                         "forbinder": f["forbinder"],
                         "begrundelse": ("Hullet ligger på naboens areal. Det kan kun lukkes "
                                         "efter aftale med naboen; til orientering."),
                         "geometry": g})
    return paa, uden


def forslag_skel(plads, areal, ledelinjer, habitater):
    """Skelstrækninger ud mod ledelinjer eller habitater uden vedplanter i dag."""
    ude = [l["geometry"] for l in ledelinjer] + [h["geometry"] for h in habitater]
    if not ude:
        return []
    naer_ude = unary_union(ude).buffer(K["naer_skel_m"] + 20)
    ved = unary_union([o["geometry"] for o in areal if o["kode"] in (3, 7, 8)]) \
        if areal else None
    byg = unary_union([o["geometry"] for o in areal if o["kode"] == 1]) if areal else None
    kant = plads.boundary
    trin = 10.0
    stykker = []
    for ring in _linjer(kant) or list(getattr(kant, "geoms", [])):
        n = max(1, int(ring.length // trin))
        for k in range(n):
            s = shapely.ops.substring(ring, k * ring.length / n, (k + 1) * ring.length / n)
            if not s.intersects(naer_ude):
                continue
            strimmel = s.buffer(K["skel_vedplante_bredde_m"]).intersection(plads)
            if strimmel.area == 0:
                continue
            if ved is not None and strimmel.intersection(ved).area / strimmel.area > 0.3:
                continue
            if byg is not None and strimmel.intersection(byg).area / strimmel.area > 0.3:
                continue
            stykker.append(s)
    if not stykker:
        return []
    flettet = shapely.line_merge(shapely.MultiLineString(stykker))
    ud = []
    for l in _linjer(flettet) or [flettet]:
        if l.length >= K["skel_forslag_min_m"]:
            ud.append({"type": "Beplant skel", "laengde_m": round(l.length, 1),
                       "forbinder": "Skel ud mod ledelinjer eller levesteder",
                       "artsgrupper": HJAELPER,
                       "begrundelse": ("Skellet vender ud mod ledelinjer eller levesteder, "
                                       "men har ingen vedplanter i dag. Hæk eller krat her "
                                       "kobler pladsen på omgivelserne."),
                       "geometry": l})
    return ud


def bindinger(plads, mp):
    navne = {"naturtyper": "§3-naturtype", "vandloeb": "§3-vandløb",
             "diger": "Beskyttet sten- eller jorddige", "habitat": "Natura 2000: habitatområde",
             "fugle": "Natura 2000: fuglebeskyttelsesområde", "ramsar": "Ramsarområde",
             "fredning": "Fredning", "soe_linje": "Søbeskyttelseslinje",
             "aa_linje": "Å-beskyttelseslinje", "skov_linje": "Skovbyggelinje"}
    rk = []
    for noegle, objekter in mp.items():
        for o in objekter:
            g = o["geometry"]
            if g is None or not g.intersects(plads):
                continue
            del_ = g.intersection(plads)
            navn = o.get("Natyp_navn") or o.get("Digetypebeskrivelse") or \
                o.get("Navn") or o.get("navn") or o.get("Temanavn") or ""
            rk.append({"Binding": navne.get(noegle, noegle), "Navn/type": str(navn),
                       "På arealet": (f"{del_.area:,.0f} m²".replace(",", ".")
                                      if del_.area > 0 else f"{del_.length:,.0f} m"
                                      .replace(",", ".")),
                       "geometry": g.intersection(plads.buffer(50))})
    return rk


# =============================================================================
# KØRSEL
# =============================================================================
def koer_kontekst(gpkg_sti, df=None, mp=None, log=print, trin=None, afbrudt=None):
    """Hele analysen for en ejendom. df: Datafordeler (valgfri; uden den bruges kun
    Miljøportalen). Returnerer {"gpkg", "xlsx", "mappe"}."""
    trin = trin or (lambda pct: None)
    afbrudt = afbrudt or _ingen

    def tjek(pct):
        if afbrudt():
            raise Afbrudt("Afbrudt af brugeren")
        trin(pct)

    areal_id, plads, areal = laes_arealdaekke(gpkg_sti)
    log(f"Naturkontekst og trædesten v{KONTEKST_VERSION}: {areal_id}, "
        f"{plads.area:,.0f} m²".replace(",", "."))
    zone = plads.buffer(K["analyse_afstand_m"])
    bbox = zone.bounds
    mp = mp or dfm.AabenTjeneste(afbrudt=afbrudt)
    mpd = hent_miljoeportal(mp, bbox, log=log)
    tjek(20)
    gd, hegn, flader, terr = {}, [], [], None
    if df is not None:
        valgte = dfm.vaelg_lag(df, None, log=log)
        gd = hent_geodanmark(df, bbox, log=log)
        tjek(35)
        hegn, flader = find_hegn(df, valgte, zone, log=log, afbrudt=afbrudt)
        tjek(50)
        terr = terraen.screening(df, valgte, plads, areal, log=log)
    else:
        log("  Uden API-nøgle: skov, søer, vandløb og hække fra Datafordeleren springes "
            "over. Kun Miljøportalens data bruges.")
    tjek(60)
    habitater = saml_habitater(mpd, gd, flader, zone)
    linjer = saml_ledelinjer(mpd, gd, hegn, habitater, zone, plads)
    naermeste = naermeste_habitater(plads, habitater)
    mtx = traedestensmatrix(plads, areal, habitater, linjer)
    ts, forbindelser = traedesten(plads, habitater, linjer)
    tjek(75)
    forslag, uden_for = opdel_efter_matrikel(
        forslag_huller(plads, linjer, habitater, areal)
        + forslag_gennem_pladsen(plads, areal, linjer, habitater)
        + forslag_skel(plads, areal, linjer, habitater), plads)
    binder = bindinger(plads, mpd)
    tjek(90)

    om = {"Ejendom": areal_id, "Grundlag": os.path.basename(gpkg_sti),
          "Kørt": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
          "Værktøj": f"Naturkontekst og trædesten v{KONTEKST_VERSION} (arealdaekke_qgis)",
          "Datafordeleren": "brugt" if df is not None else "ikke brugt (ingen API-nøgle)",
          "Rækkevidder": "; ".join(f"{g['navn']}: {g['raekkevidde_m']} m" for g in ARTSGRUPPER)
          + ". Vejledende størrelsesordener; justeres efter faglig vurdering.",
          "Bemærk": ("Forslagslinjer og vurderinger er et beregnet grundlag, ikke en "
                     "anbefaling. §3-registreringen er vejledende. Lys om natten, "
                     "næringsforhold og artsforekomster skal vurderes i felten."),
          "Kilde": KILDE_MP + (" " + KILDE if df is not None else ""),
          "Parametre": json.dumps(K, ensure_ascii=False, default=str)}
    mappe = os.path.dirname(os.path.abspath(gpkg_sti))
    stamme = os.path.join(mappe, f"{areal_id}_naturkontekst_v{KONTEKST_VERSION_FIL}")
    filer = {"mappe": mappe, "gpkg": stamme + ".gpkg", "xlsx": stamme + ".xlsx"}
    skriv_kontekst_gpkg(filer["gpkg"], plads, habitater, linjer, forslag, forbindelser,
                        binder, om, terr, uden_for)
    skriv_kontekst_excel(filer["xlsx"], areal_id, naermeste, ts, forslag, binder, om,
                         mtx, terraen.punkter(terr, plads), uden_for)

    for r in mtx:
        log(f"    {r['Levestedstype'][:40]:<40} {r['Status i omgivelserne (forslag)']}")
    for r in naermeste:
        log(f"    {r['Habitattype']:<24} nærmeste "
            f"{'-' if r['Nærmeste (m)'] is None else str(r['Nærmeste (m)']) + ' m'} "
            f"{r['Retning']}")
    for r in ts:
        log(f"    {r['Artsgruppe']:<44} grupper: {r['Adskilte grupper pladsen kan forbinde']}")
    log(f"    Huller uden for matriklen (til orientering): {len(uden_for)}")
    log(f"    Ledelinjer: {len(linjer)}, forslag til nye: {len(forslag)}, "
        f"bindinger på arealet: {len(binder)}")
    log(f"\n  Gemt: {filer['xlsx']}\n         {filer['gpkg']}")
    trin(100)
    return filer


# =============================================================================
# FILER
# =============================================================================
def skriv_kontekst_gpkg(sti, plads, habitater, linjer, forslag, forbindelser, binder, om,
                        terr=None, uden_for=None):
    gpkg.ny_fil(sti)
    stile = {}
    if uden_for:
        geo.skriv_lag(sti, "huller_uden_for_matriklen", uden_for,
                      [("type", str), ("laengde_m", float), ("forbinder", str),
                       ("begrundelse", str)], "LineString")
        stile["huller_uden_for_matriklen"] = stil.qml_linje((150, 150, 150), 0.6, stiplet=True)
    if terr:
        if terr["fugtighed"]:
            geo.skriv_lag(sti, "terraen_fugtighed", terr["fugtighed"],
                          [("klasse", str), ("areal_m2", float)], "MultiPolygon")
            stile["terraen_fugtighed"] = stil.qml_kategoriseret(
                "klasse", [("Relativt fugtig", "Relativt fugtig", (90, 150, 220)),
                           ("Relativt tør", "Relativt tør", (235, 200, 110))], "fill",
                alpha=110)
        if terr["lavninger"]:
            geo.skriv_lag(sti, "terraen_lavninger", terr["lavninger"],
                          [("max_dybde_m", float), ("volumen_m3", float), ("areal_m2", float),
                           ("andel_vand_pct", float)], "MultiPolygon")
            stile["terraen_lavninger"] = stil.qml_kontur((20, 70, 180), 0.8)
        if terr["skraenter"]:
            geo.skriv_lag(sti, "terraen_sydskraenter", terr["skraenter"],
                          [("haeldning_grader", float), ("eksposition_grader", float),
                           ("hoejdeforskel_m", float), ("areal_m2", float)], "MultiPolygon")
            stile["terraen_sydskraenter"] = stil.qml_kontur((220, 60, 20), 0.8)
    if habitater:
        geo.skriv_lag(sti, "habitater", habitater,
                      [("kategori", str), ("navn", str), ("kilde", str)], "MultiPolygon")
        stile["habitater"] = stil.qml_kategoriseret(
            "kategori", [(k, k, d["farve"]) for k, d in HABITATER.items()], "fill")
    if linjer:
        geo.skriv_lag(sti, "ledelinjer", linjer,
                      [("type", str), ("kilde", str), ("laengde_m", float)], "LineString")
        stile["ledelinjer"] = stil.qml_kategoriseret(
            "type", [(k, k, v) for k, v in LEDELINJER.items()], "line", bredde_mm=0.9)
    if forslag:
        geo.skriv_lag(sti, "forslag", forslag,
                      [("type", str), ("laengde_m", float), ("forbinder", str),
                       ("artsgrupper", str), ("begrundelse", str)], "LineString")
        stile["forslag"] = stil.qml_linje(FORSLAG_FARVE, 1.6, stiplet=True)
    if forbindelser:
        geo.skriv_lag(sti, "forbindelser", forbindelser,
                      [("artsgruppe", str), ("habitat", str), ("afstand_m", float)],
                      "LineString")
        stile["forbindelser"] = stil.qml_linje((120, 120, 120), 0.4, stiplet=True)
    felter_b = [("Binding", str), ("Navn/type", str), ("På arealet", str)]
    b_flader, b_linjer = [], []
    for b in binder:
        for d in _flader(b["geometry"]):
            b_flader.append(dict(b, geometry=d))
        for d in _linjer(b["geometry"]):
            b_linjer.append(dict(b, geometry=d))
    if b_flader:
        geo.skriv_lag(sti, "bindinger", b_flader, felter_b, "MultiPolygon")
        stile["bindinger"] = stil.qml_kontur((200, 30, 30), 0.5)
    if b_linjer:
        geo.skriv_lag(sti, "bindinger_linjer", b_linjer, felter_b, "LineString")
        stile["bindinger_linjer"] = stil.qml_linje((200, 30, 30), 0.8)
    buffere = [{"afstand_m": float(b), "geometry": plads.buffer(b).boundary}
               for b in K["buffere_m"]]
    geo.skriv_lag(sti, "buffere", buffere, [("afstand_m", float)], "MultiLineString")
    stile["buffere"] = stil.qml_linje((90, 90, 90), 0.3, stiplet=True)
    geo.skriv_lag(sti, "matrikel", [{"areal_m2": round(plads.area, 1), "geometry": plads}],
                  [("areal_m2", float)], "MultiPolygon")
    stile["matrikel"] = stil.qml_kontur((30, 30, 30), 0.7)
    gpkg.gem_stile_i_gpkg(sti, stile)
    gpkg.skriv_tabel_i_gpkg(sti, "om_analysen", ["emne", "vaerdi"], list(om.items()))


def skriv_kontekst_excel(sti, titel, naermeste, ts, forslag, binder, om, mtx=None,
                         terr_punkter=None, uden_for=None):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    wb = Workbook()
    fed = Font(bold=True)

    def ark(navn, raekker, kolonner, overskrift=None, ombryd=()):
        ws = wb.active if wb.active.title == "Sheet" else wb.create_sheet()
        ws.title = navn
        r0 = 1
        if overskrift:
            ws.cell(row=1, column=1, value=overskrift).font = Font(bold=True, size=13)
            r0 = 3
        for j, k in enumerate(kolonner, 1):
            ws.cell(row=r0, column=j, value=k).font = fed
        for i, rk in enumerate(raekker, r0 + 1):
            for j, k in enumerate(kolonner, 1):
                c = ws.cell(row=i, column=j, value=rk.get(k))
                if k in ombryd:
                    c.alignment = Alignment(wrap_text=True, vertical="top")
                else:
                    c.alignment = Alignment(vertical="top")
        for j, k in enumerate(kolonner, 1):
            bredde = max([len(str(k))] + [len(str(rk.get(k) or "")) for rk in raekker])
            ws.column_dimensions[ws.cell(row=r0, column=j).column_letter].width = \
                60 if k in ombryd else min(max(bredde + 2, 10), 45)
        return ws

    if mtx:
        _matrixark(wb, titel, mtx)
    if terr_punkter:
        ark("Terræn på arealet", terr_punkter,
            ["Punkt", "Resultat", "Betydning for tiltag", "Forbehold"],
            f"Terrænscreening af arealet (Danmarks Højdemodel): {titel}",
            ombryd=("Resultat", "Betydning for tiltag", "Forbehold"))
    ark("Nærmeste habitater", naermeste, list(naermeste[0].keys()),
        f"Nærmeste habitater: {titel}")
    ark("Trædesten pr. artsgruppe", ts, list(ts[0].keys()), f"Trædestensværdi: {titel}",
        ombryd=("Vurdering", "Relevante trædestenshabitater på pladsen", "Kildehabitater"))
    ark("Forslag til ledelinjer", forslag,
        ["type", "laengde_m", "forbinder", "artsgrupper", "begrundelse"],
        "Forslag til nye ledelinjer på pladsen (kandidater; se laget 'forslag')",
        ombryd=("begrundelse", "artsgrupper"))
    if uden_for:
        ark("Huller uden for matriklen", uden_for,
            ["type", "laengde_m", "forbinder", "begrundelse"],
            "Huller i ledelinjer uden for matriklen (til orientering; kræver aftale med "
            "naboen)", ombryd=("begrundelse",))
    ark("Bindinger", binder, ["Binding", "Navn/type", "På arealet"],
        "Bindinger på arealet")
    ark("Om analysen", [{"Emne": k, "Værdi": v} for k, v in om.items()], ["Emne", "Værdi"],
        ombryd=("Værdi",))
    wb.save(sti)


def _matrixark(wb, titel, mtx):
    """Første ark: levestedstype x afstandsklasse, til faglig finjustering."""
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    ws = wb.active
    ws.title = "Trædestensmatrix"
    ws.cell(row=1, column=1, value=f"Trædestensmatrix: {titel}").font = Font(bold=True,
                                                                             size=13)
    ws.cell(row=2, column=1, value=(
        "Hvad findes inden for 300 m og 1 km af pladsen (uden for skellet), hvad er der på "
        "pladsen i dag, og hvilke trædestens-tiltag giver mening. Status og vurdering er "
        "beregnede forslag ud fra registrene; ret dem i kolonnen 'Din vurdering'."))
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=6)
    ws.cell(row=2, column=1).alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[2].height = 32
    kol = list(mtx[0].keys())
    bredde = {"Levestedstype": 28, "Nærmeste": 22, "På pladsen i dag": 30,
              "Status i omgivelserne (forslag)": 18, "Vurdering (forslag)": 42,
              "Bruges af": 36, "Trædesten og tiltag på pladsen": 55, "Din vurdering": 36}
    from .kontekst_parametre import AFSTANDSKLASSER as AK
    for a in AK:
        bredde[a["navn"]] = 30
    tynd = Side(style="thin", color="BBBBBB")
    kant = Border(left=tynd, right=tynd, top=tynd, bottom=tynd)
    hoved = PatternFill("solid", fgColor="E2EFDA")
    status_farve = {"Mangler ≤ 1 km": "F8CBAD", "Kun 300 m – 1 km": "FFE699",
                    "Findes ≤ 300 m": "C6E0B4", "Mangler": "F8CBAD",
                    "Findes i omgivelserne": "FFE699", "Findes ved skellet": "C6E0B4"}
    r0 = 4
    for j, k in enumerate(kol, 1):
        tekst = k
        for a in AK:
            if k == a["navn"]:
                tekst = f"{k}\n{a['arter']}"
        c = ws.cell(row=r0, column=j, value=tekst)
        c.font = Font(bold=True)
        c.fill = hoved
        c.border = kant
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[c.column_letter].width = bredde.get(k, 20)
    ws.row_dimensions[r0].height = 62
    for i, rk in enumerate(mtx, r0 + 1):
        for j, k in enumerate(kol, 1):
            c = ws.cell(row=i, column=j, value=rk.get(k))
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.border = kant
            if k == "Levestedstype":
                c.font = Font(bold=True)
            if k == "Status i omgivelserne (forslag)" and rk.get(k) in status_farve:
                c.fill = PatternFill("solid", fgColor=status_farve[rk[k]])
        ws.row_dimensions[i].height = 105
    ws.freeze_panes = ws.cell(row=r0 + 1, column=2)
    n = r0 + len(mtx) + 2
    noter = [
        "Sådan læses matrixen",
        "Afstandene måles fra skellet; arealer og procenter gælder zonen uden for pladsen. "
        "'Adskilte grupper': forekomster, der ligger længere fra hinanden end afstanden, "
        "men inden for den fra pladsen. Pladsen kan da fungere som trædesten mellem dem.",
        "Komplementaritet: pladsen gør størst gavn ved at levere det, omgivelserne mangler, "
        "ikke mere af det, der allerede findes rigeligt.",
        "Grundlaget er registrene (§3 er vejledende; små eller uregistrerede elementer som "
        "rabatter, brakmarker, haver og små vandhuller mangler). 'Mangler' betyder 'mangler "
        "i registrene' og bør tjekkes på luftfoto og i felten. Blomsterressourcer og "
        "redesteder (bar jord, døde stængler, dødt ved) findes ikke i data.",
        "Afstandsklasser (vejledende): små solitære bier fouragerer typisk 100-300 m "
        "(Gathmann & Tscharntke 2002; Greenleaf et al. 2007; Zurbuchen et al. 2010); "
        "paddernes landlevested ligger overvejende inden for ca. 300 m af vandhullet "
        "(Semlitsch & Bodie 2003); humlebier flyver flere hundrede meter til 1-1,5 km "
        "(Knight et al. 2005; Osborne et al. 2008).",
    ]
    for k, t in enumerate(noter):
        c = ws.cell(row=n + k, column=1, value=t)
        if k == 0:
            c.font = Font(bold=True)
        else:
            ws.merge_cells(start_row=n + k, start_column=1, end_row=n + k, end_column=6)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            ws.row_dimensions[n + k].height = 46
