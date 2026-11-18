# -*- coding: utf-8 -*-
"""Polygoner: fra klassekort til arealdaekke, indsættelse af præcise GeoDanmark-flader
og store træer, naturlaget og arealopgørelse.

Rækker er dicts med mindst "kode" og "geometry" (shapely, EPSG:25832). Logikken er
den samme som i arealdaekke_v5_9.py (der brugte GeoDataFrames).
"""

import numpy as np
import shapely
from shapely.ops import unary_union

from .geo import polygoniser_raster
from .parametre import KLASSER, NATUR_NAVNE


def dele(g):
    """Delgeometrier ét niveau ned (som GeoDataFrame.explode)."""
    if g is None or g.is_empty:
        return []
    return list(getattr(g, "geoms", [g]))


def _afslut(raekker, navne=KLASSER):
    ud = []
    for r in raekker:
        for d in dele(r["geometry"]):
            if d.geom_type == "Polygon" and not d.is_empty:
                ud.append({"kode": int(r["kode"]), "klasse": navne.get(int(r["kode"])),
                           "areal_m2": round(d.area, 1), "geometry": d})
    return ud


def polygoniser(k, maske, grid, navne, p):
    """Én polygon pr. sammenhængende flade, kanter forenklet som en sammenhængende
    dækning (ingen huller eller overlap mellem naboklasser)."""
    par = polygoniser_raster(k, maske & (k > 0), grid)
    if not par:
        return None
    arr = np.array([g for g, _ in par], dtype=object)
    koder = [v for _, v in par]
    tol = p["polygon_udglatning_m"]
    if tol > 0:
        try:
            arr = shapely.coverage_simplify(arr, tol)
        except Exception:   # ældre shapely/GEOS (< 2.1 / 3.12): forenkl hver for sig
            arr = shapely.simplify(arr, tol, preserve_topology=True)
    return _afslut([{"kode": kd, "geometry": g} for kd, g in zip(koder, arr)], navne)


def indsaet_vektorflader(pa, geom, lag, erstat_koder=(1, 6), sliver_m2=1.0):
    """Indsætter præcise vektorflader i arealdaekke. lag = [(kode, [geometrier]), ...] i
    prioriteret rækkefølge (den første vinder ved overlap). Rasterpolygoner med koder i
    erstat_koder fjernes og erstattes; de øvrige beskæres. Huller og splinter under
    sliver_m2 gives til den nabo (helst ikke bygning, vand eller store træer), som de deler
    længst grænse med, så laget fortsat dækker matriklen uden huller og overlap."""
    laaste = {k for k, _ in lag}
    nye, optaget = [], None
    for kode, geoms in lag:
        dl = [g.intersection(geom) for g in geoms if g is not None and not g.is_empty]
        dl = [d for d in dl if not d.is_empty and d.area > 0]
        if not dl:
            continue
        u = unary_union(dl)
        if optaget is not None:
            u = u.difference(optaget)
        if u.is_empty:
            continue
        for d in dele(u):
            if d.geom_type == "Polygon" and d.area > 0:
                nye.append({"kode": kode, "geometry": d})
        optaget = u if optaget is None else optaget.union(u)
    if pa is None or optaget is None:
        return pa
    rest, splinter = [], []
    for r in pa:
        if r["kode"] in erstat_koder:
            continue
        for d in dele(r["geometry"].difference(optaget)):
            if d.geom_type != "Polygon":
                continue
            (splinter if d.area < sliver_m2 else rest).append({"kode": r["kode"], "geometry": d})
    alle = rest + nye
    huller = geom.difference(unary_union([a["geometry"] for a in alle]))
    pulje = [h for h in dele(huller) if h.geom_type == "Polygon" and h.area > 0]
    pulje += [s["geometry"] for s in splinter]
    if pulje and alle:
        geoms = [a["geometry"] for a in alle]
        idx = shapely.STRtree(geoms)
        tildel = {}
        for h in pulje:
            hb = h.buffer(0.05)
            kand = sorted(int(i) for i in idx.query(hb, predicate="intersects"))
            if not kand:
                continue
            frie = [i for i in kand if alle[i]["kode"] not in laaste] or kand
            bedst = max(frie, key=lambda i: geoms[i].buffer(0.05).intersection(h.boundary).length)
            tildel.setdefault(bedst, []).append(h)
        for i, hs in tildel.items():
            alle[i] = {"kode": alle[i]["kode"], "geometry": unary_union([geoms[i]] + hs)}
    return _afslut(alle)


def lav_naturlag(cirkler, pa, p):
    """Træer (cirkler) og krat (polygoner fra arealdaekke), der hver for sig eller
    sammen danner sammenhængende flader >= natur_min_areal."""
    alle = [{"kode": 2, "hoejde_m": c["hoejde_m"], "krone_m2": c["krone_m2"],
             "geometry": c["geometry"]} for c in (cirkler or [])]
    alle += [{"kode": 3, "hoejde_m": None, "krone_m2": None, "geometry": r["geometry"]}
             for r in (pa or []) if r["kode"] == 3]
    if not alle:
        return None
    enheder = [g for g in dele(unary_union([a["geometry"] for a in alle]))
               if g.area >= p["natur_min_areal"]]
    if not enheder:
        return None
    tree = shapely.STRtree(enheder)
    natur = []
    for a in alle:
        if len(tree.query(a["geometry"], predicate="intersects")):
            natur.append(dict(a, element=NATUR_NAVNE[a["kode"]],
                              areal_m2=round(a["geometry"].area, 1)))
    return natur


def arealer_pr_kode(raekker):
    """m² pr. klassekode ud fra polygonernes geometri."""
    ud = {}
    for r in raekker or []:
        ud[int(r["kode"])] = ud.get(int(r["kode"]), 0.0) + r["geometry"].area
    return ud


def union(raekker):
    return unary_union([r["geometry"] for r in raekker]) if raekker else None
