# -*- coding: utf-8 -*-
"""Ledelinjer i landskabet og ruter gennem pladsen (numpy/scipy/shapely).

  vedplanter_maske        vedplanter over hegn_min_hoejde med grønt signal
  del_flade_og_linje      brede, store flader (skov/krat) mod smalle linjer (hække,
                          læhegn, trærækker)
  skelet / skelet_til_linjer   smalle flader -> midterlinjer (Zhang-Suen-udtynding)
  mindste_rute            billigste rute på et omkostningsraster (Dijkstra)

Ingen afhængighed af QGIS eller netværk.
"""

import numpy as np
import shapely
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import LineString, MultiLineString

from .klassifikation import _cirkel


def vedplanter_maske(ndsm, ndvi, byg_maske, k):
    h = np.nan_to_num(ndsm, nan=0.0)
    ved = (h >= k["hegn_min_hoejde"]) & (ndvi >= k["hegn_ndvi_min"]) & ~byg_maske
    return ved


def del_flade_og_linje(ved, res, k):
    """(flade, linje): flade = brede dele af sammenhængende vedplanter >= skov_min_areal;
    linje = smalle vedplanter (hække, læhegn, trærækker). Huller mellem kroner op til
    ca. 2 m lukkes først, så trærækker hænger sammen."""
    luk = max(1, int(round(1.0 / res)))
    ved = ndimage.binary_closing(ved, structure=_cirkel(luk)) | ved
    bred = ndimage.binary_opening(ved, structure=_cirkel(k["hegn_max_bredde_m"] / 2 / res))
    lab, n = ndimage.label(bred, structure=np.ones((3, 3)))
    flade = np.zeros(ved.shape, dtype=bool)
    if n:
        areal = np.bincount(lab.ravel())[1:] * res * res
        flade = np.isin(lab, np.flatnonzero(areal >= k["skov_min_areal_m2"]) + 1)
    # Alt, der ikke er skov/krat-flade, indgår i linjerne. Tidligere blev brede klumper
    # (> hegn_max_bredde, men < skov_min_areal) smidt helt væk, så en trægruppe i et
    # læhegn klippede hegnet over.
    linje = ved & ~ndimage.binary_dilation(flade, structure=_cirkel(1))
    return flade, linje


def skelet(maske):
    """Zhang-Suen-udtynding til 1 celle brede midterlinjer."""
    img = np.pad(maske.astype(np.uint8), 1)
    while True:
        aendret = False
        for trin in (0, 1):
            p2, p3, p4 = img[:-2, 1:-1], img[:-2, 2:], img[1:-1, 2:]
            p5, p6, p7 = img[2:, 2:], img[2:, 1:-1], img[2:, :-2]
            p8, p9, p1 = img[1:-1, :-2], img[:-2, :-2], img[1:-1, 1:-1]
            b = p2 + p3 + p4 + p5 + p6 + p7 + p8 + p9
            sek = [p2, p3, p4, p5, p6, p7, p8, p9, p2]
            a = sum(((sek[i] == 0) & (sek[i + 1] == 1)).astype(np.uint8) for i in range(8))
            if trin == 0:
                c = ((p2 * p4 * p6) == 0) & ((p4 * p6 * p8) == 0)
            else:
                c = ((p2 * p4 * p8) == 0) & ((p2 * p6 * p8) == 0)
            fjern = (p1 == 1) & (b >= 2) & (b <= 6) & (a == 1) & c
            if fjern.any():
                img[1:-1, 1:-1][fjern] = 0
                aendret = True
        if not aendret:
            return img[1:-1, 1:-1].astype(bool)


def skelet_til_linjer(sk, grid, min_laengde, udglatning=0.0, spore_max=0.0):
    """Skeletceller -> LineStrings i kortkoordinater (8-naboskab, uden dobbelte
    diagonaler), sammensat og filtreret på længde."""
    rr, cc = np.nonzero(sk)
    if rr.size == 0:
        return []
    s = set(zip(rr.tolist(), cc.tolist()))
    x = lambda c: grid.c + (c + 0.5) * grid.a
    y = lambda r: grid.f + (r + 0.5) * grid.e
    seg = []
    for r, c in s:
        for dr, dc in ((0, 1), (1, 0)):
            if (r + dr, c + dc) in s:
                seg.append(((x(c), y(r)), (x(c + dc), y(r + dr))))
        for dc in (1, -1):                      # diagonal kun uden ortogonal omvej
            if (r + 1, c + dc) in s and (r, c + dc) not in s and (r + 1, c) not in s:
                seg.append(((x(c), y(r)), (x(c + dc), y(r + 1))))
    if not seg:
        return []
    flettet = shapely.line_merge(MultiLineString(seg))
    linjer = list(getattr(flettet, "geoms", [flettet]))
    if spore_max > 0:
        linjer = beskaer_sporer(linjer, spore_max)
    if udglatning > 0:
        linjer = [l.simplify(udglatning) for l in linjer]
    return [l for l in linjer if l.length >= min_laengde]


def beskaer_sporer(linjer, spore_max, runder=10):
    """Fjern korte sidegrene (sporer) fra et skelet og flet igen. Et skelet af en bred hæk
    har mange små sidegrene; hver af dem deler hovedlinjen i stykker, som derefter kan
    falde under minimumslængden. En spore er en linje med en fri ende, hvis anden ende
    rammer et knudepunkt (>= 3 linjer), og som er kortere end spore_max."""
    def nk(p):
        return (round(p[0], 3), round(p[1], 3))

    for _ in range(runder):
        grad = {}
        for l in linjer:
            for p in (l.coords[0], l.coords[-1]):
                grad[nk(p)] = grad.get(nk(p), 0) + 1
        # Pr. knudepunkt fjernes kun den korteste frie gren pr. runde. Ellers ville også
        # hovedlinjens sidste stykke (fri ende, men ikke en sidegren) blive fjernet.
        kandidat = {}
        for i, l in enumerate(linjer):
            a, b = nk(l.coords[0]), nk(l.coords[-1])
            if l.length >= spore_max or min(grad[a], grad[b]) != 1:
                continue
            knude = a if grad[a] >= 3 else (b if grad[b] >= 3 else None)
            if knude is not None and (knude not in kandidat
                                      or l.length < linjer[kandidat[knude]].length):
                kandidat[knude] = i
        if not kandidat:
            return linjer
        fjern = set(kandidat.values())
        behold = [l for i, l in enumerate(linjer) if i not in fjern]
        if not behold:
            return linjer
        flettet = shapely.line_merge(MultiLineString(behold))
        linjer = list(getattr(flettet, "geoms", [flettet]))
    return linjer


def mindste_rute(omkostning, start, slut):
    """Billigste 8-naboskabsrute mellem cellerne start og slut ((række, søjle)).
    omkostning: float-raster pr. celle; np.inf = umulig. Returnerer (liste af celler,
    samlet omkostning) eller (None, inf)."""
    h, w = omkostning.shape
    idx = np.arange(h * w).reshape(h, w)
    fri = np.isfinite(omkostning)
    rk, sk, vk = [], [], []
    for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
        r0, r1 = max(0, -dr), h - max(0, dr)
        c0, c1 = max(0, -dc), w - max(0, dc)
        a = (slice(r0, r1), slice(c0, c1))
        b = (slice(r0 + dr, r1 + dr), slice(c0 + dc, c1 + dc))
        ok = fri[a] & fri[b]
        vaegt = (omkostning[a] + omkostning[b]) / 2 * (np.sqrt(2) if dr and dc else 1.0)
        rk.append(idx[a][ok])
        sk.append(idx[b][ok])
        vk.append(vaegt[ok])
    rk, sk, vk = np.concatenate(rk), np.concatenate(sk), np.concatenate(vk)
    g = coo_matrix((np.concatenate([vk, vk]), (np.concatenate([rk, sk]),
                                               np.concatenate([sk, rk]))),
                   shape=(h * w, h * w)).tocsr()
    s, t = idx[start], idx[slut]
    dist, forg = dijkstra(g, indices=s, return_predecessors=True)
    if not np.isfinite(dist[t]):
        return None, float("inf")
    sti = [t]
    while sti[-1] != s:
        sti.append(forg[sti[-1]])
    return [(int(i // w), int(i % w)) for i in reversed(sti)], float(dist[t])


def celler_til_linje(celler, grid, udglatning=0.0):
    pkt = [(grid.c + (c + 0.5) * grid.a, grid.f + (r + 0.5) * grid.e) for r, c in celler]
    if len(pkt) < 2:
        return None
    l = LineString(pkt)
    return l.simplify(udglatning) if udglatning > 0 else l


def _graf(omkostning):
    h, w = omkostning.shape
    idx = np.arange(h * w).reshape(h, w)
    fri = np.isfinite(omkostning)
    rk, sk, vk = [], [], []
    for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
        r0, r1 = max(0, -dr), h - max(0, dr)
        c0, c1 = max(0, -dc), w - max(0, dc)
        a = (slice(r0, r1), slice(c0, c1))
        b = (slice(r0 + dr, r1 + dr), slice(c0 + dc, c1 + dc))
        ok = fri[a] & fri[b]
        vaegt = (omkostning[a] + omkostning[b]) / 2 * (np.sqrt(2) if dr and dc else 1.0)
        rk.append(idx[a][ok])
        sk.append(idx[b][ok])
        vk.append(vaegt[ok])
    rk, sk, vk = np.concatenate(rk), np.concatenate(sk), np.concatenate(vk)
    return coo_matrix((np.concatenate([vk, vk]), (np.concatenate([rk, sk]),
                                                  np.concatenate([sk, rk]))),
                      shape=(h * w, h * w)).tocsr(), idx


def rutenet(omkostning, celler):
    """Billigste ruter mellem alle par af celler. Returnerer (afstandsmatrix,
    rute(i, j) -> liste af celler eller None)."""
    g, idx = _graf(omkostning)
    w = omkostning.shape[1]
    noder = [int(idx[c]) for c in celler]
    dist, forg = dijkstra(g, indices=noder, return_predecessors=True)
    d = dist[:, noder]

    def rute(i, j):
        if not np.isfinite(d[i, j]):
            return None
        s, t = noder[i], noder[j]
        sti = [t]
        while sti[-1] != s:
            sti.append(forg[i, sti[-1]])
        return [(int(n // w), int(n % w)) for n in reversed(sti)]

    return d, rute


def mst(d):
    """Kanterne (i, j) i et mindste udspændende træ over afstandsmatricen d
    (uendelige afstande udelades)."""
    n = d.shape[0]
    par = list(range(n))

    def rod(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a

    kanter = sorted((d[i, j], i, j) for i in range(n) for j in range(i + 1, n)
                    if np.isfinite(d[i, j]))
    ud = []
    for _, i, j in kanter:
        ri, rj = rod(i), rod(j)
        if ri != rj:
            par[ri] = rj
            ud.append((i, j))
    return ud
