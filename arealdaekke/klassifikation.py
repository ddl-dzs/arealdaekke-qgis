# -*- coding: utf-8 -*-
"""Signaler og klassifikation på celleniveau (numpy/scipy).

Uændret fra arealdaekke_v5_9.py, bortset fra at traekroner_som_cirkler returnerer en
liste af dicts i stedet for en GeoDataFrame. Ingen afhængighed af QGIS eller GDAL,
så modulet kan testes direkte med pytest.
"""

import numpy as np
from scipy import ndimage

from .parametre import LAASTE_KODER


# =============================================================================
# SIGNALER
# =============================================================================
def ndvi_fra_cir(cir):
    """CIR-billede: bånd 1 = NIR, bånd 2 = rød, bånd 3 = grøn."""
    nir, roed = cir[0].astype(np.float32), cir[1].astype(np.float32)
    return (nir - roed) / np.maximum(nir + roed, 1.0)


def exg_fra_rgb(rgb):
    """Excess green på normaliserede farvekoordinater: 2g - r - b."""
    a = rgb.astype(np.float32)
    s = np.maximum(a.sum(axis=0), 1.0)
    r, g, b = a[0] / s, a[1] / s, a[2] / s
    return 2 * g - r - b


def roedhed_fra_rgb(rgb):
    """(R - B) / (R + B): brunlig jord er positiv, grå asfalt og beton omkring 0."""
    r, b = rgb[0].astype(np.float32), rgb[2].astype(np.float32)
    return (r - b) / np.maximum(r + b, 1.0)


def gulhed_fra_rgb(rgb):
    """(R + G - 2B) / (R + G + 2B): halmgule, visne strå er positive."""
    a = rgb.astype(np.float32)
    return (a[0] + a[1] - 2 * a[2]) / np.maximum(a[0] + a[1] + 2 * a[2], 1.0)


def roed_groen_fra_rgb(rgb):
    """(R - G) / (R + G): visne strå og jord er positive, grønt græs negativt."""
    a = rgb.astype(np.float32)
    return (a[0] - a[1]) / np.maximum(a[0] + a[1], 1.0)


def tekstur_fra(baand, stoerrelse=5):
    """Lokal standardafvigelse (0-1-skala) i et vindue: langt græs er uroligt."""
    x = baand.astype(np.float32) / 255.0
    m1 = ndimage.uniform_filter(x, stoerrelse)
    m2 = ndimage.uniform_filter(x * x, stoerrelse)
    return np.sqrt(np.maximum(m2 - m1 * m1, 0))


def otsu_taerskel(v, bins=256):
    v = v[np.isfinite(v)]
    if v.size < 100:
        return None
    hist, kanter = np.histogram(v, bins=bins)
    c = (kanter[:-1] + kanter[1:]) / 2
    w0 = np.cumsum(hist)
    w1 = w0[-1] - w0
    s0 = np.cumsum(hist * c)
    with np.errstate(divide="ignore", invalid="ignore"):
        m0 = s0 / w0
        m1 = (s0[-1] - s0) / w1
        mellem = w0 * w1 * (m0 - m1) ** 2
    return float(c[np.nanargmax(mellem)])


# =============================================================================
# KLASSIFIKATION
# =============================================================================
def _cirkel(radius_px):
    rr = int(np.ceil(radius_px))
    y, x = np.ogrid[-rr:rr + 1, -rr:rr + 1]
    return (x * x + y * y) <= radius_px * radius_px


def jordsignatur(vi, vi_veg_min, roedhed, p):
    if roedhed is None:
        return np.zeros(vi.shape, dtype=bool)
    jord = ((vi >= p["barjord_ndvi_min"]) & (roedhed >= p["barjord_roedhed_min"])
            ).astype(np.float32)
    return (ndimage.uniform_filter(jord, size=3) > 0.5) & (vi < vi_veg_min)


def klassificer_jord(byg_maske, vand_maske, vi, vi_veg_min, roedhed, p):
    """Jordoverfladen: 1 bygning, 6 vand, 4 græs (grønt eller jordsignatur), 5 befæstet."""
    f = np.full(vi.shape, 5, dtype=np.uint8)
    f[(vi >= vi_veg_min) | jordsignatur(vi, vi_veg_min, roedhed, p)] = 4
    f[vand_maske] = 6
    f[byg_maske] = 1
    return f


def find_strukturer(ndsm, vi, ved_vi_min, byg_maske, flader, p, nir_overskud=None):
    """Vedplanter med bindinger. Returnerer (klasser, trae): klasser er 0 (ingen),
    2 (>= trae_min_hoejde) og 3 (lavere); trae er alle vedplanter >= trae_min_hoejde."""
    res = p["oploesning_m"]
    h = np.nan_to_num(ndsm, nan=0.0)
    buffer = ndimage.binary_dilation(byg_maske, structure=_cirkel(p["bygning_buffer_m"] / res))
    naer = ndimage.binary_dilation(byg_maske, structure=_cirkel(p["bygning_naer_m"] / res))
    tydeligt_groen = vi >= p["ved_ndvi_sikker"]
    if nir_overskud is not None:
        tydeligt_groen &= nir_overskud >= p["ved_nir_overskud_min"]
    ved = ((h >= p["krat_min_hoejde"]) & (vi >= ved_vi_min) & ~buffer & (flader != 6)
           & (tydeligt_groen | ~naer))
    # Lave objekter, der mest er omgivet af befæstet (biler, containere)
    lab, n = ndimage.label(ved, structure=np.ones((3, 3)))
    if n:
        otte = np.ones((3, 3), dtype=bool)
        stoerrelse = np.bincount(lab.ravel())[1:] * res * res
        maxh = ndimage.maximum(h, lab, index=np.arange(1, n + 1))
        kandidater = np.flatnonzero(maxh < p["trae_min_hoejde"]) + 1
        udsnit = ndimage.find_objects(lab)
        for cid in kandidater:
            sl = udsnit[cid - 1]
            r0, r1 = max(sl[0].start - 1, 0), min(sl[0].stop + 1, lab.shape[0])
            c0, c1 = max(sl[1].start - 1, 0), min(sl[1].stop + 1, lab.shape[1])
            obj = lab[r0:r1, c0:c1] == cid
            ring = ndimage.binary_dilation(obj, structure=otte) & ~obj
            omkring = flader[r0:r1, c0:c1][ring]
            andel_bef = np.mean(omkring == 5) if omkring.size else 0.0
            fjern = stoerrelse[cid - 1] < p["bil_max_areal"] and andel_bef >= 0.5
            if not fjern and andel_bef >= p["bil_ring_befaestet"]:
                fjern = np.median(tydeligt_groen[r0:r1, c0:c1][obj]) < 0.5
            if fjern:
                ved[r0:r1, c0:c1][obj] = False
    trae = ved & (h >= p["trae_min_hoejde"])          # til trædække (også smalle rækker)
    s_ = np.zeros(h.shape, dtype=np.uint8)
    s_[trae] = 2
    s_[ved & (h < p["trae_min_hoejde"])] = 3
    return s_, trae


def fyld_under_kroner(flader, daekket, areal_maske):
    """Jorden under vedplanter og andre hævede objekter (biler, containere) får
    klasse efter nærmeste synlige jord."""
    kilde = np.isin(flader, (4, 5, 6, 8)) & ~daekket & areal_maske
    under = daekket & areal_maske & (flader != 1)
    if not kilde.any() or not under.any():
        return flader
    _, (ri, ci) = ndimage.distance_transform_edt(~kilde, return_indices=True)
    ud = flader.copy()
    ud[under] = flader[ri[under], ci[under]]
    return ud


def _rundhed(rr, cc):
    """Areal / mindste omsluttende cirkel for en krone (pixelkoordinater)."""
    import shapely
    from shapely.geometry import MultiPoint
    if rr.size < 5:
        return 1.0
    hjoerner = np.concatenate([np.column_stack([cc + dx, rr + dy])
                               for dx in (0, 1) for dy in (0, 1)])
    radius = shapely.minimum_bounding_radius(MultiPoint(hjoerner).convex_hull)
    return float(rr.size / (np.pi * radius * radius)) if radius > 0 else 1.0


def klassificer_vedplanter(v, ndsm, areal_maske, p):
    """v: 0/2/3 fra find_strukturer. Returnerer (klasser, kroner, antal):
    klasser 0, 8 store træer, 3 krat og trægrupper, 7 hæk, bede og bytræer;
    kroner = alle kroner (til trædække); antal = {"store": n, "by": n} inden for arealet."""
    res = p["oploesning_m"]
    h = np.nan_to_num(ndsm, nan=0.0)
    ved = v > 0
    ud = np.zeros(v.shape, dtype=np.uint8)
    antal = {"store": 0, "by": 0}
    if not ved.any():
        return ud, np.zeros(v.shape, dtype=bool), antal
    otte = np.ones((3, 3), dtype=bool)
    krone_px = ved & (h >= p["krone_min_hoejde"])
    lab, n = ndimage.label(krone_px, structure=otte)
    kroner = np.zeros(v.shape, dtype=bool)
    rund = np.zeros(v.shape, dtype=bool)
    if n:
        top = ndimage.maximum(h, lab, index=np.arange(1, n + 1))
        med_top = np.flatnonzero(top >= p["trae_min_hoejde"]) + 1
        kroner = np.isin(lab, med_top)
        udsnit = ndimage.find_objects(lab)
        for cid in med_top:
            sl = udsnit[cid - 1]
            plet = lab[sl] == cid
            rr, cc = np.nonzero(plet)
            if _rundhed(rr, cc) < p["rundhed_min"]:
                continue
            areal = rr.size * res * res
            kode = 8 if areal >= p["natur_min_areal"] else 7
            ud[sl][plet] = kode
            rund[sl] |= plet
            mr, mc = int(round(rr.mean())) + sl[0].start, int(round(cc.mean())) + sl[1].start
            if areal_maske[mr, mc]:
                antal["store" if kode == 8 else "by"] += 1
    # Lav kant om enkeltstående træer lægges til fladen
    kant = ndimage.binary_dilation(rund, structure=_cirkel(p["krone_min_hoejde"] / res))
    rest = ved & ~rund & ~(kant & (h < p["krone_min_hoejde"]))
    # Øvrige vedplanter: brede flader >= natur_min_areal = krat og trægrupper; ellers 7
    smal = rest & ~ndimage.binary_opening(rest, structure=_cirkel(p["haek_max_bredde"] / 2 / res))
    bred = rest & ~smal
    lab2, n2 = ndimage.label(bred, structure=otte)
    natur = np.zeros(v.shape, dtype=bool)
    if n2:
        stoerrelse = np.bincount(lab2.ravel())[1:] * res * res
        natur = np.isin(lab2, np.flatnonzero(stoerrelse >= p["natur_min_areal"]) + 1)
    ud[rest & natur] = 3
    ud[rest & ~natur] = 7
    return ud, kroner, antal


def traekroner_som_cirkler(kroner, ndsm, transform, p):
    """Én cirkel pr. træ: liste af {"kode", "hoejde_m", "krone_m2", "geometry"}. Smalle dele (hække under haek_max_bredde) fjernes fra kronerne;
    toppe = lokale maksima (mindst traetop_min_afstand_m fra hinanden); hver krone deles
    mellem sine toppe (nærmeste top); cirkel om toppen med samme areal som kronedelens
    ydre (konvekse) omrids gange krone_radius_faktor. Omridset svarer bedre til kronen
    med blade end de celler, laserskanningen før løvspring rammer."""
    from shapely.geometry import Point, MultiPoint
    res = p["oploesning_m"]
    tom = []
    h = np.nan_to_num(ndsm, nan=0.0).astype(np.float32)
    # Bladløse kroner: luk huller mellem grenene, før smalle strukturer (hække) fjernes
    luk = int(round(p["krone_luk_m"] / res))
    kr0 = kroner
    if luk > 0:
        kr0 = ndimage.binary_fill_holes(ndimage.binary_closing(kroner, structure=_cirkel(luk)) | kroner)
    kr = kr0 & ndimage.binary_opening(kr0, structure=_cirkel(p["haek_max_bredde"] / 2 / res))
    if not kr.any():
        return tom
    glat = ndimage.gaussian_filter(np.where(kr, h, 0), 1.0)
    vindue = max(3, int(round(p["traetop_min_afstand_m"] / res)) | 1)
    toppe = (glat >= ndimage.maximum_filter(glat, size=vindue) - 1e-6) & kr & \
            (h >= p["trae_min_hoejde"])
    lab, n = ndimage.label(kr, structure=np.ones((3, 3)))
    rows = []
    for cid, sl in enumerate(ndimage.find_objects(lab), start=1):
        if sl is None:
            continue
        krone = lab[sl] == cid
        tp = toppe[sl] & krone
        tlab, nt = ndimage.label(tp, structure=np.ones((3, 3)))
        if nt == 0:                                        # ingen top fundet: brug højeste punkt
            hk = np.where(krone, h[sl], -1)
            tlab = np.zeros(krone.shape, dtype=np.int32)
            tlab[np.unravel_index(np.argmax(hk), hk.shape)] = 1
            nt = 1
        _, (ri, ci) = ndimage.distance_transform_edt(tlab == 0, return_indices=True)
        tildelt = np.where(krone, tlab[ri, ci], 0)          # nærmeste top inden for kronen
        for tid in range(1, nt + 1):
            del_ = tildelt == tid
            if del_.sum() * res * res < p["mmu_trae_m2"]:
                continue
            rr, cc = np.nonzero(del_)                       # kronens ydre omrids (konveks)
            hj = np.concatenate([np.column_stack([cc + dx, rr + dy])
                                 for dx in (0, 1) for dy in (0, 1)]).astype(float)
            areal = MultiPoint(hj).convex_hull.area * res * res
            pr, pc = np.argwhere(tlab == tid)[0]
            r_, c_ = pr + sl[0].start, pc + sl[1].start
            x = transform.c + (c_ + 0.5) * transform.a
            y = transform.f + (r_ + 0.5) * transform.e
            radius = np.sqrt(areal / np.pi) * p["krone_radius_faktor"]
            rows.append({"kode": 2, "hoejde_m": round(float(h[r_, c_]), 1),
                         "krone_m2": round(float(np.pi * radius ** 2), 1),
                         "geometry": Point(x, y).buffer(radius, 24)})
    return rows


def flertal(k, maske, stoerrelse, med_nul=False, laast=None):
    """Flertalsfilter: hver celle får den klasse, der vejer mest i et rundt (gaussisk)
    vindue omkring den. Celler i
    'laast' (fx bygninger) ændres ikke, og andre klasser kan ikke blive til dem."""
    if stoerrelse < 2:
        return k
    vaerdier = [int(v) for v in np.unique(k[maske]) if med_nul or v > 0]
    if len(vaerdier) < 2:
        return k
    sigma = stoerrelse / 3.0          # rundt (gaussisk) vindue: ingen trappetrin på skrå kanter
    score = np.stack([ndimage.gaussian_filter(((k == v) & maske).astype(np.float32),
                                              sigma=sigma) for v in vaerdier])
    ud = np.array(vaerdier, dtype=np.uint8)[np.argmax(score, axis=0)]
    ud = np.where(maske, ud, 0).astype(np.uint8)
    if laast is not None:
        laast_kode = k[laast & maske]
        ud[laast & maske] = laast_kode
        fejl = ~laast & maske & np.isin(ud, np.unique(laast_kode))
        ud[fejl] = k[fejl]
    return ud


def generaliser(k, maske, p, med_nul=False, mmu=None, laaste=LAASTE_KODER):
    """Lægger sammenhængende pletter under minimumsarealet til den mest udbredte
    naboklasse. mmu: {kode: m²} (standard p["mmu_m2"]). Låste klasser (bygning, vand)
    ændres ikke, og andre pletter lægges ikke til dem, hvis der er andre naboer."""
    res2 = p["oploesning_m"] ** 2
    mmu = mmu or {}
    ud = np.where(maske, k, 0).astype(np.uint8)
    otte = np.ones((3, 3), dtype=bool)
    for _ in range(5):
        aendret = False
        koder = [int(v) for v in np.unique(ud[maske]) if (med_nul or v > 0) and v not in laaste]
        for kode in koder:
            min_px = mmu.get(kode, p["mmu_m2"]) / res2
            lab, n = ndimage.label((ud == kode) & maske, structure=otte)
            if n == 0:
                continue
            stoerrelse = np.bincount(lab.ravel())
            smaa = np.flatnonzero(stoerrelse[1:] < min_px) + 1
            udsnit = ndimage.find_objects(lab)
            for cid in smaa:
                sl = udsnit[cid - 1]
                r0, r1 = max(sl[0].start - 1, 0), min(sl[0].stop + 1, ud.shape[0])
                c0, c1 = max(sl[1].start - 1, 0), min(sl[1].stop + 1, ud.shape[1])
                plet = lab[r0:r1, c0:c1] == cid
                ring = (ndimage.binary_dilation(plet, structure=otte) & ~plet
                        & maske[r0:r1, c0:c1])
                naboer = ud[r0:r1, c0:c1][ring]
                if not med_nul:
                    naboer = naboer[naboer > 0]
                frie = naboer[~np.isin(naboer, laaste)]
                naboer = frie if frie.size else naboer
                if naboer.size:
                    ny = np.bincount(naboer).argmax()
                    if ny != kode:
                        ud[r0:r1, c0:c1][plet] = ny
                        aendret = True
        if not aendret:
            break
    return ud

