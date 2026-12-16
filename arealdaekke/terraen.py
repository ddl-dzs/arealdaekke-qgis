# -*- coding: utf-8 -*-
"""Terrænscreening af arealet ud fra Danmarks Højdemodel (terrænmodellen):

1. Lavninger: hvor vand samler sig (dybde under 'overløbsniveau', priority-flood).
2. Fugtighedsindeks (TWI = ln(a / tan β); a = specifikt opstrømsareal fra
   multiple-flow-direction, tan β = lokal hældning). Et relativt mål: viser, hvor på
   pladsen vand samler sig, ikke den faktiske fugtighed.
3. Sydvendte skrænter: hældning >= terraen_skraent_min_grader og eksposition SØ-SV,
   uden bygninger og uden skygge fra krat og store træer (arealdækket).

Ingen qgis-import (testes med pytest)."""

import heapq
import math

import numpy as np
from scipy import ndimage
from shapely.ops import unary_union

from . import geo
from .kontekst_parametre import K

NABO = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


# =============================================================================
# RASTERBEREGNINGER (rene numpy-funktioner)
# =============================================================================
def fyld(z, eps=1e-4):
    """Priority-flood (Barnes et al. 2014). Returnerer (fyldt, fyldt_eps): fyldt = terræn
    med lavninger fyldt til overløbsniveau (til dybden); fyldt_eps = det samme med et
    lille fald over fladerne, så vandet kan ledes (til afstrømningen). NaN = udløb."""
    h, w = z.shape
    zz = np.where(np.isfinite(z), z, -np.inf)
    fyldt = zz.copy()
    feps = zz.copy()
    lukket = np.zeros(z.shape, dtype=bool)
    kø = []
    for r in range(h):
        for c in range(w):
            if r in (0, h - 1) or c in (0, w - 1) or not np.isfinite(z[r, c]):
                lukket[r, c] = True
                heapq.heappush(kø, (feps[r, c], r, c))
    while kø:
        _, r, c = heapq.heappop(kø)
        for dr, dc in NABO:
            rr, cc = r + dr, c + dc
            if 0 <= rr < h and 0 <= cc < w and not lukket[rr, cc]:
                lukket[rr, cc] = True
                fyldt[rr, cc] = max(zz[rr, cc], fyldt[r, c])
                feps[rr, cc] = max(zz[rr, cc], feps[r, c] + eps)
                heapq.heappush(kø, (feps[rr, cc], rr, cc))
    fyldt[~np.isfinite(z)] = np.nan
    feps[~np.isfinite(z)] = np.nan
    return fyldt, feps


def haeldning_eksposition(z, res):
    """(hældning i grader, eksposition i grader fra nord med uret: den retning, skråningen
    vender). Kanter og NaN giver NaN."""
    gr, gc = np.gradient(z, res)          # gr: ændring pr. m mod syd (rækker nedad)
    dzdx, dzdy = gc, -gr                  # øst, nord
    hael = np.degrees(np.arctan(np.hypot(dzdx, dzdy)))
    ekspo = (np.degrees(np.arctan2(-dzdx, -dzdy)) + 360.0) % 360.0
    return hael, ekspo


def opstroemsareal(feps, res, p=1.1):
    """Opstrømsareal (m²) med multiple flow direction (Freeman 1991; vægt
    (tan β)^p x konturlængde). feps skal være drænbar (fyld(...)[1])."""
    h, w = feps.shape
    acc = np.where(np.isfinite(feps), res * res, 0.0)
    orden = np.argsort(np.where(np.isfinite(feps), feps, -np.inf), axis=None)[::-1]
    afst = [math.hypot(dr, dc) * res for dr, dc in NABO]
    kontur = [res * (0.354 if dr and dc else 0.5) for dr, dc in NABO]
    for idx in orden:
        r, c = divmod(int(idx), w)
        z0 = feps[r, c]
        if not np.isfinite(z0):
            continue
        maal, vaegt = [], []
        for k, (dr, dc) in enumerate(NABO):
            rr, cc = r + dr, c + dc
            if 0 <= rr < h and 0 <= cc < w:
                z1 = feps[rr, cc]
                if np.isfinite(z1) and z1 < z0:
                    maal.append((rr, cc))
                    vaegt.append(((z0 - z1) / afst[k]) ** p * kontur[k])
        if maal:
            s = sum(vaegt)
            a = acc[r, c]
            for (rr, cc), v in zip(maal, vaegt):
                acc[rr, cc] += a * v / s
    return acc


def fugtighedsindeks(z, res):
    """TWI = ln(a / tan β), a = opstrømsareal / cellebredde. Hældningen tages på let
    udglattet terræn, mindst 0,1 %. I lavninger (vandet står, til det når
    overløbsniveau) sættes hældningen til minimum, så de får høj værdi."""
    zg = ndimage.gaussian_filter(np.nan_to_num(z, nan=np.nanmean(z)), 1.0)
    fyldt, feps = fyld(np.where(np.isfinite(z), zg, np.nan))
    a = opstroemsareal(feps, res) / res
    hael, _ = haeldning_eksposition(zg, res)
    tanb = np.maximum(np.tan(np.radians(hael)), 0.001)
    tanb[np.nan_to_num(fyldt - zg, nan=0.0) > K["lavning_kant_m"]] = 0.001
    twi = np.log(np.maximum(a, res) / tanb)
    twi[~np.isfinite(z)] = np.nan
    return twi


# =============================================================================
# SCREENING
# =============================================================================
def _flader_fra_maske(maske, grid, min_areal):
    ud = []
    for g, v in geo.polygoniser_raster(maske.astype(np.uint8), maske, grid):
        if v == 1 and g.area >= min_areal:
            ud.append(g)
    return ud


def _middel(x, faktor):
    """Blokmiddel (fx 1 m -> 2 m). Kanter, der ikke går op, skæres fra."""
    h, w = (x.shape[0] // faktor) * faktor, (x.shape[1] // faktor) * faktor
    return np.nanmean(x[:h, :w].reshape(h // faktor, faktor, w // faktor, faktor), axis=(1, 3))


def screening_fra_dtm(dtm, grid, plads, areal):
    """Kerneberegningen (uden netværk). dtm: terrænmodel på grid (fin opløsning).
    Returnerer {"lavninger", "fugtighed", "skraenter"}: lister af dicts med geometry."""
    res = grid.a
    inde = geo.rasteriser([plads], grid)

    # --- 3. Sydvendte skrænter (fin opløsning) ---------------------------------
    zg = ndimage.gaussian_filter(np.nan_to_num(dtm, nan=float(np.nanmean(dtm))),
                                 K["terraen_udglatning_m"] / res)
    hael, ekspo = haeldning_eksposition(zg, res)
    lo, hi = K["terraen_syd_eksposition"]
    syd = (hael >= K["terraen_skraent_min_grader"]) & (ekspo >= lo) & (ekspo <= hi) & inde
    skygge = [o["geometry"] for o in (areal or []) if o["kode"] in (1, 3, 8)]
    if skygge:
        syd &= ~geo.rasteriser([unary_union(skygge).buffer(1.0)], grid)
    syd = ndimage.binary_opening(syd, structure=np.ones((2, 2))) if syd.any() else syd
    skraenter = []
    for g in _flader_fra_maske(syd, grid, K["terraen_skraent_min_areal_m2"]):
        m = geo.rasteriser([g], grid) & syd
        skraenter.append({"haeldning_grader": round(float(np.nanmean(hael[m])), 1),
                          "eksposition_grader": round(float(np.nanmean(ekspo[m]))),
                          "hoejdeforskel_m": round(float(np.nanmax(dtm[m]) - np.nanmin(dtm[m])), 2)
                          if m.any() else 0.0,
                          "areal_m2": round(g.area, 1), "geometry": g})

    # --- 1. og 2. Lavninger og fugtighed (grovere opløsning) ---------------------
    f = max(1, int(round(K["terraen_hydro_oploesning_m"] / res)))
    zh = _middel(dtm, f) if f > 1 else dtm
    gh = geo.Grid(grid.c, grid.f, res * f, zh.shape[1], zh.shape[0])
    inde_h = geo.rasteriser([plads], gh)
    fyldt, _ = fyld(zh)
    dybde = np.nan_to_num(fyldt - zh, nan=0.0)
    lav = (dybde >= K["lavning_kant_m"]) & inde_h
    lavninger = []
    lab, n = ndimage.label(lav, structure=np.ones((3, 3)))
    if n:
        maks = ndimage.maximum(dybde, lab, index=np.arange(1, n + 1))
        beholde = np.zeros(lav.shape, dtype=bool)
        for i, d in enumerate(maks, 1):
            if d >= K["lavning_min_dybde_m"]:
                beholde |= lab == i
        vand = [o["geometry"] for o in (areal or []) if o["kode"] == 6]
        vand_g = unary_union(vand) if vand else None
        for g in _flader_fra_maske(beholde, gh, K["lavning_min_areal_m2"]):
            m = geo.rasteriser([g], gh) & beholde
            lavninger.append({
                "max_dybde_m": round(float(dybde[m].max()), 2) if m.any() else 0.0,
                "volumen_m3": round(float(dybde[m].sum()) * gh.a * gh.a, 1),
                "areal_m2": round(g.area, 1),
                "andel_vand_pct": round(100 * g.intersection(vand_g).area / g.area)
                if vand_g is not None else 0,
                "geometry": g})

    twi = fugtighedsindeks(zh, gh.a)
    fugtighed = []
    vaerdier = twi[inde_h & np.isfinite(twi)]
    if vaerdier.size >= 20:
        twi_g = ndimage.gaussian_filter(np.nan_to_num(twi, nan=float(np.nanmedian(twi))), 1.5)
        p_lo, p_hi = np.percentile(twi_g[inde_h], [25, 75])
        klasse = np.zeros(twi.shape, dtype=np.uint8)
        klasse[(twi_g >= p_hi) & inde_h] = 1
        klasse[(twi_g <= p_lo) & inde_h] = 2
        for k, navn in ((1, "Relativt fugtig"), (2, "Relativt tør")):
            m = klasse == k
            m = ndimage.binary_opening(m, structure=np.ones((2, 2))) if m.any() else m
            for g in _flader_fra_maske(m, gh, K["fugtighed_min_areal_m2"]):
                fugtighed.append({"klasse": navn, "areal_m2": round(g.area, 1),
                                  "geometry": g})
    return {"lavninger": lavninger, "fugtighed": fugtighed, "skraenter": skraenter}


def screening(df, valgte_lag, plads, areal, log=print):
    """Henter terrænmodellen over pladsen (+ opland) og laver screeningen."""
    from . import datafordeler as dfm
    grid = geo.lav_grid(plads.bounds, K["terraen_oploesning_m"], K["terraen_opland_m"])
    log(f"  Terrænscreening: {grid.bredde} x {grid.hoejde} celler à "
        f"{K['terraen_oploesning_m']} m")
    dtm = dfm.hent_wcs(df, valgte_lag["dtm"], grid)
    if not np.isfinite(dtm).any():
        log("  Terrænmodellen gav ingen værdier; terrænscreeningen springes over.")
        return None
    t = screening_fra_dtm(dtm, grid, plads, areal)
    log(f"  Lavninger: {len(t['lavninger'])}, sydvendte skrænter: {len(t['skraenter'])}")
    return t


def punkter(t, plads):
    """De tre punkter til Excel: [{"Punkt", "Resultat", "Betydning for tiltag",
    "Forbehold"}]."""
    if t is None:
        tom = "Ikke beregnet (kræver API-nøgle til Datafordeleren)."
        return [{"Punkt": p, "Resultat": tom, "Betydning for tiltag": "",
                 "Forbehold": ""} for p in ("Lavninger", "Fugtighedsindeks",
                                            "Sydvendte skrænter")]

    def ha(m2):
        return f"{m2:,.0f} m²".replace(",", ".")

    lv = t["lavninger"]
    if lv:
        stoerst = max(lv, key=lambda x: x["max_dybde_m"])
        r1 = (f"{len(lv)} lavning{'er' if len(lv) > 1 else ''}, i alt {ha(sum(x['areal_m2'] for x in lv))}; "
              f"dybeste {str(stoerst['max_dybde_m']).replace('.', ',')} m under "
              f"overløbsniveau ({ha(stoerst['areal_m2'])}).")
    else:
        r1 = (f"Ingen lavninger dybere end {str(K['lavning_min_dybde_m']).replace('.', ',')} m "
              f"og større end {K['lavning_min_areal_m2']:.0f} m².")
    fu = [x for x in t["fugtighed"] if x["klasse"] == "Relativt fugtig"]
    tr = [x for x in t["fugtighed"] if x["klasse"] == "Relativt tør"]
    r2 = (f"Relativt fugtigst: {ha(sum(x['areal_m2'] for x in fu))} "
          f"({round(100 * sum(x['areal_m2'] for x in fu) / plads.area)} % af pladsen); "
          f"relativt tørrest: {ha(sum(x['areal_m2'] for x in tr))}. Se laget terraen_fugtighed.")
    sk = t["skraenter"]
    if sk:
        r3 = (f"{len(sk)} sydvendt{'e' if len(sk) > 1 else ''} skrænt"
              f"{'er' if len(sk) > 1 else ''}, i alt {ha(sum(x['areal_m2'] for x in sk))}; "
              f"største {ha(max(x['areal_m2'] for x in sk))}.")
    else:
        r3 = "Ingen sydvendte skrænter uden skygge fundet."
    return [
        {"Punkt": "Lavninger", "Resultat": r1,
         "Betydning for tiltag": "Her samler regnvand sig. Kandidater til vandhul eller "
         "fugtig, sent slået eng. Et vandhul holder bedst vand på lerjord eller ved høj "
         "grundvandsstand.",
         "Forbehold": "Terrænmodellen viser ikke dræn eller rør under veje; dybden er "
         "terrænets, ikke en vandstand. Jordart og grundvand afgør, om der står vand."},
        {"Punkt": "Fugtighedsindeks", "Resultat": r2,
         "Betydning for tiltag": "Fugtige zoner: frøblanding til fugtig bund, uklippede "
         "partier. Tørre zoner: overdrevs- og sandmarksblanding, bar jord.",
         "Forbehold": "Et relativt mål inden for pladsen (øverste og nederste fjerdedel af "
         "indekset), ikke målt fugtighed. Jordart og grundvand afgør den faktiske fugtighed."},
        {"Punkt": "Sydvendte skrænter", "Resultat": r3,
         "Betydning for tiltag": "Kandidater til redesteder for jordrugende bier: hold dele "
         "bare eller lavt bevoksede, evt. blotlæg sand.",
         "Forbehold": f"Hældning ≥ {K['terraen_skraent_min_grader']:.0f}° mod SØ-SV. Skygge er "
         "fraregnet ud fra krat og store træer i arealdækket. Om jorden er sandet og "
         "bar, ses i felten."},
    ]
