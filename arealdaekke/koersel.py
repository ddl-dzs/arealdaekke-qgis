# -*- coding: utf-8 -*-
"""Kørsel pr. ejendom, genberegning fra en rettet GeoPackage-fil og kalibrering.

Uafhængig af QGIS: log(), trin() og afbrudt() er kaldbare objekter, som QGIS-
algoritmen kobler til Processing-loggen, statuslinjen og Annullér-knappen.
Beregningen er den samme som i arealdaekke_v5_9.py.
"""

import datetime as dt
import json
import math
import os

import numpy as np
from scipy import ndimage

from . import datafordeler as dfm
from . import excel, geo, gpkg, klassifikation as kl, stil, vektor
from .fejl import Afbrudt, ArealdaekkeFejl
from .parametre import (GAMLE_KODER, GRUPPER, GRUPPER_V50, GRUPPER_V51, KILDE,
                        KLASSE_FARVER, KLASSER, KLASSER_V50, KLASSER_V51, LAASTE_KODER,
                        LAG, NATUR_KODER, P, SCRIPT_NAVN, URL, VERSION, VERSION_FIL)


class Valg:
    """Indstillinger for en kørsel (svarer til kommandolinjens tilvalg)."""

    def __init__(self, ud="resultater", ndvi_otsu=False, gem_mellemlag=False,
                 kalibreringspunkter=None):
        self.ud = ud
        self.ndvi_otsu = ndvi_otsu
        self.gem_mellemlag = gem_mellemlag
        self.kalibreringspunkter = kalibreringspunkter   # [(x, y, manuel_klasse), ...]


def _ingen(*_a, **_k):
    return False


def _polygonflader(objekter):
    return [o["geometry"] for o in objekter
            if o.get("geometry") is not None
            and o["geometry"].geom_type in ("Polygon", "MultiPolygon")]


# =============================================================================
# KØRSEL PR. AREAL
# =============================================================================
def koer_areal(df, areal_id, geom, meta, valg, valgte_lag, lokale_bygninger,
               log=print, trin=None, afbrudt=None):
    trin = trin or (lambda pct: None)
    afbrudt = afbrudt or _ingen

    def tjek(pct):
        if afbrudt():
            raise Afbrudt("Afbrudt af brugeren")
        trin(pct)

    res = P["oploesning_m"]
    celle = res * res
    grid = geo.lav_grid(geom.bounds, res, P["buffer_m"])
    bbox = grid.bbox
    log(f"  {areal_id}: {geom.area:,.0f} m², grid {grid.bredde} x {grid.hoejde} celler")

    # Bygninger og søer fra GeoDanmark
    import shapely
    if lokale_bygninger is not None:
        boks = shapely.box(*bbox)
        byg = [g for g in lokale_bygninger if g is not None and g.intersects(boks)]
        byg = [g for g in byg if g.geom_type in ("Polygon", "MultiPolygon")]
    else:
        byg = _polygonflader(df.wfs_hent(URL["geodanmark_wfs"], valgte_lag["bygning"], bbox=bbox))
    tjek(5)
    byg_maske = geo.rasteriser(byg, grid)
    areal_maske = geo.rasteriser([geom], grid)
    soe_geoms = []
    if valgte_lag.get("soe"):
        soe_geoms = _polygonflader(df.wfs_hent(URL["geodanmark_wfs"], valgte_lag["soe"], bbox=bbox))
    antal_soeer = len(soe_geoms)
    vand_maske = geo.rasteriser(soe_geoms, grid)
    tjek(10)

    # Højdemodel -> nDSM
    dtm = dfm.hent_wcs(df, valgte_lag["dtm"], grid)
    tjek(20)
    dsm = dfm.hent_wcs(df, valgte_lag["dsm"], grid)
    tjek(30)
    ndsm = np.clip(dsm - dtm, 0, None)
    manglende_hoejde = float(np.isnan(ndsm[areal_maske]).mean() * 100) if areal_maske.any() else 0.0
    if P["ndsm_medianfilter"]:
        ndsm = ndimage.median_filter(np.nan_to_num(ndsm, nan=0.0), size=P["ndsm_medianfilter"])

    # Ortofoto -> signaler
    har_nir = valgte_lag["orto_cir"] is not None
    if har_nir:
        billede = dfm.hent_wms(df, valgte_lag["orto_cir"], grid)
        vi = kl.ndvi_fra_cir(billede)
        vi_veg_min, krat_vi_min, indeks = P["ndvi_veg_min"], P["ved_ndvi_min"], "NDVI (CIR)"
    else:
        billede = dfm.hent_wms(df, valgte_lag["orto_rgb"], grid)
        vi = kl.exg_fra_rgb(billede)
        vi_veg_min, krat_vi_min, indeks = P["exg_veg_min"], P["krat_exg_min"], "ExG (RGB)"
    tjek(40)
    lys = billede.astype(np.float32).mean(axis=0)
    rgb = dfm.hent_wms(df, valgte_lag["orto_rgb"], grid) if har_nir else billede
    tjek(50)
    roedhed = kl.roedhed_fra_rgb(rgb)
    nir_overskud = (billede[0].astype(np.float32) - billede[1].astype(np.float32)) if har_nir \
        else None
    if valg.ndvi_otsu:
        lav = areal_maske & ~byg_maske & (ndsm < P["krat_min_hoejde"])
        t = kl.otsu_taerskel(vi[lav])
        if t is not None:
            vi_veg_min = t

    # Klassifikation
    jord = kl.klassificer_jord(byg_maske, vand_maske, vi, vi_veg_min, roedhed, P)
    s_raa, _ = kl.find_strukturer(ndsm, vi, krat_vi_min, byg_maske, jord, P, nir_overskud)
    hoej = np.nan_to_num(ndsm, nan=0.0) >= P["krat_min_hoejde"]
    jord = kl.fyld_under_kroner(jord, (s_raa > 0) | (hoej & ~byg_maske), areal_maske)
    laast = byg_maske | vand_maske
    jord_g = kl.flertal(np.where(areal_maske, jord, 0), areal_maske, P["udglatning_jord_px"],
                        laast=laast)
    tjek(60)
    v_klasser, kroner, _ = kl.klassificer_vedplanter(s_raa, ndsm, areal_maske, P)
    ved_g = kl.flertal(np.where(areal_maske, v_klasser, 0), areal_maske, P["udglatning_ved_px"],
                       med_nul=True)
    k = jord_g.copy()
    over = (ved_g > 0) & ~np.isin(jord_g, LAASTE_KODER) & areal_maske
    k[over] = ved_g[over]                                    # set oppefra: vedplanter øverst
    k = kl.generaliser(k, areal_maske, P, mmu={5: P["mmu_befaestet_m2"], 7: P["mmu_haek_m2"]})
    tjek(70)
    trae = kl.flertal(np.where(areal_maske & kroner, 2, 0).astype(np.uint8), areal_maske,
                      P["udglatning_ved_px"], med_nul=True)
    trae = kl.generaliser(trae, areal_maske, P, med_nul=True, laaste=(),
                          mmu={2: P["mmu_trae_m2"], 0: P["mmu_trae_m2"]})
    trae[byg_maske] = 0
    trae_over_bef = float(((trae > 0) & (jord_g == 5) & areal_maske).sum() * celle)

    # Træer som cirkler (top på matriklen)
    alle_cirkler = kl.traekroner_som_cirkler(kroner, ndsm, grid, P)
    cirkler = [c for c in alle_cirkler if c["geometry"].centroid.within(geom)]
    store = [c for c in cirkler if c["krone_m2"] >= P["natur_min_areal"]]
    tjek(80)

    # Polygoner: rasterklasser, derefter præcise bygninger, søer og store træer (cirkler)
    k[k == 8] = 3                     # runde rasterkroner afløses af cirklerne for store træer
    pa = vektor.polygoniser(k, areal_maske, grid, KLASSER, P)
    pa = vektor.indsaet_vektorflader(pa, geom, [(1, byg), (6, soe_geoms),
                                                (8, [c["geometry"] for c in store])])
    antal_traeer = {"store": len(store), "by": 0}
    if cirkler and pa:
        smaa = [c for c in cirkler if c["krone_m2"] < P["natur_min_areal"]]
        hbt = vektor.union([r for r in pa if r["kode"] == 7])
        if smaa and hbt is not None:
            antal_traeer["by"] = int(sum(c["geometry"].centroid.within(hbt) for c in smaa))
    klasse_m2 = vektor.arealer_pr_kode(pa)
    trae_m2 = float(vektor.union(cirkler).intersection(geom).area) if cirkler else 0.0
    kroneareal_m2 = float(sum(c["geometry"].area for c in cirkler))
    natur = vektor.lav_naturlag(cirkler, pa, P)
    natur_m2 = sum(klasse_m2.get(kd, 0) for kd in NATUR_KODER)
    fordeling, klasser = excel.lav_tabeller(
        klasse_m2, trae_m2, geom.area,
        {"Naturelementer i alt (store træer + krat og trægrupper)": natur_m2,
         "Trækroner over befæstet (indgår i grønt)": trae_over_bef},
        antal={8: antal_traeer["store"], 7: antal_traeer["by"]})
    tjek(90)

    reg = meta.get("registreret_areal")
    orto = valgte_lag["orto_cir"] or valgte_lag["orto_rgb"]
    om = {
        "Ejendom": str(areal_id),
        "Matrikler": "; ".join(meta.get("matrikler") or []) or "egne polygoner",
        "Matrikel, polygonareal (m²)": round(geom.area, 1),
        "Matrikel, registreret areal (m²)": reg if reg is not None else "",
        "Kørt": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Script": f"{SCRIPT_NAVN} (samme beregning som arealdaekke_v5_9.py)",
        "Ortofoto": orto + (f" (årgang {valgte_lag['orto_aar']})" if valgte_lag.get("orto_aar") else ""),
        "Vegetationsindeks": indeks,
        "Bygninger og søer": f"GeoDanmark ({len(byg)} bygninger, {antal_soeer} søer)",
        "Træer med top på matriklen": len(cirkler),
        "Trædække (m²)": round(trae_m2),
        "Samlet kroneareal (m²)": round(kroneareal_m2),
        "Opgørelse": "Set oppefra. Arealer fra polygonerne, skaleret til matriklens polygonareal.",
        "Kilde": KILDE,
        "Parametre": json.dumps(P, ensure_ascii=False),
    }

    # Skriv filer
    mappe = os.path.join(valg.ud, str(areal_id))          # én mappe pr. ejendom
    os.makedirs(mappe, exist_ok=True)
    stamme = os.path.join(mappe, f"{areal_id}_v{VERSION_FIL}")
    faktor = geom.area / sum(klasse_m2.values()) if klasse_m2 else 1.0
    filer = {"mappe": mappe, "xlsx": stamme + "_arealer.xlsx",
             "gpkg": stamme + "_arealdaekke.gpkg", "tif": stamme + "_arealdaekke.tif",
             "log": stamme + "_log.json"}
    excel.skriv_excel(filer["xlsx"], fordeling, klasser, om,
                      {k_: v_ * faktor for k_, v_ in klasse_m2.items()}, trae_m2,
                      titel=str(areal_id), kroneareal_m2=kroneareal_m2)
    gpkg.skriv_gpkg(filer["gpkg"], pa, natur, geom, om, log=log)
    geo.skriv_tif(filer["tif"], k, grid, "uint8", nodata=0, farver=KLASSE_FARVER)
    if valg.gem_mellemlag:
        signaler = {"ndsm": ndsm, "vegetationsindeks": vi, "roedhed": roedhed,
                    "tekstur": kl.tekstur_fra(billede[0]),
                    "lysstyrke": rgb.astype(np.float32).mean(axis=0) / 255,
                    "gulhed": kl.gulhed_fra_rgb(rgb), "roed_groen": kl.roed_groen_fra_rgb(rgb)}
        filer["mellemlag"] = []
        for navn, v in signaler.items():
            sti = f"{stamme}_{navn}.tif"
            geo.skriv_tif(sti, np.where(areal_maske, v, -9999), grid, "float32", nodata=-9999)
            filer["mellemlag"].append(sti)
    if valg.kalibreringspunkter:
        kalibrering(valg.kalibreringspunkter, grid, jord_g, areal_maske,
                    {"ndvi": vi, "roedhed": roedhed, "ndsm": ndsm, "lysstyrke": lys},
                    KLASSER, stamme, log=log)

    antal_pol = {KLASSER[kd]: sum(1 for r in pa if r["kode"] == kd) for kd in KLASSER
                 if pa and any(r["kode"] == kd for r in pa)}
    loggen = {"script": SCRIPT_NAVN, "koert": dt.datetime.now().isoformat(timespec="seconds"),
              "areal_id": str(areal_id), "polygonareal_m2": round(geom.area, 1),
              "registreret_areal_m2": reg, "matrikler": meta.get("matrikler"),
              "vegetationsindeks": indeks, "anvendt_vegetationsgraense": round(float(vi_veg_min), 4),
              "celler_uden_hoejdedata_pct": round(manglende_hoejde, 2),
              "antal_bygningspolygoner": len(byg), "antal_soepolygoner": antal_soeer,
              "antal_polygoner_pr_klasse": antal_pol,
              "traer_med_top_paa_matriklen": len(cirkler),
              "traedaekke_m2": round(trae_m2), "samlet_kroneareal_m2": round(kroneareal_m2),
              "antal_store_traeer": antal_traeer["store"], "antal_bytraeer": antal_traeer["by"],
              "arealfordeling": {r["Kategori"]: r["Areal (m²)"] for r in fordeling
                                 if r["Areal (m²)"] is not None},
              "lag": valgte_lag, "parametre": P, "kilde": om["Kilde"]}
    with open(filer["log"], "w", encoding="utf-8") as f:
        json.dump(loggen, f, ensure_ascii=False, indent=2, default=str)

    if manglende_hoejde > 1:
        log(f"    ADVARSEL: {manglende_hoejde:.1f} % af arealet mangler højdedata")
    for r in fordeling:
        if r["Kategori"]:
            log(f"    {r['Kategori']:<10} {excel.dk_tal(r['Areal (m²)']):>10} m²  "
                f"({excel.dk_tal(r['Andel (%)'], 1)} %)")
    log("    Polygoner: " + ", ".join(f"{n} {a}" for n, a in antal_pol.items()))
    log(f"    Store træer: {antal_traeer['store']}, bytræer: {antal_traeer['by']}")
    trin(100)

    raekke = {"id": areal_id, "polygonareal_m2": round(geom.area, 1), "registreret_areal_m2": reg}
    for r in fordeling:
        if r["Kategori"]:
            raekke[f"{r['Kategori']} (m²)"] = r["Areal (m²)"]
            raekke[f"{r['Kategori']} (%)"] = r["Andel (%)"]
    return raekke, filer


def koer_alle(df, arealer, valg, lokale_bygninger=None, log=print, fremskridt=None,
              afbrudt=None, antal=None):
    """arealer: iterable af (id, geometri, meta). Returnerer (samlet, filer pr. id)."""
    fremskridt = fremskridt or (lambda pct: None)
    afbrudt = afbrudt or _ingen
    log(SCRIPT_NAVN)
    valgte_lag = dfm.vaelg_lag(df, lokale_bygninger, log=log)
    log(f"  Lag: bygning={valgte_lag['bygning']}, ortofoto="
        f"{valgte_lag['orto_cir'] or valgte_lag['orto_rgb']}")
    samlet, alle_filer = [], {}
    n = max(antal or 1, 1)
    for i, (areal_id, geom, meta) in enumerate(arealer):
        if afbrudt():
            raise Afbrudt("Afbrudt af brugeren")
        if geom is None:
            log(f"  FEJL ved {areal_id}: {meta['fejl']}")
            samlet.append({"id": areal_id, "fejl": meta["fejl"]})
            continue
        try:
            raekke, filer = koer_areal(
                df, areal_id, geom, meta, valg, valgte_lag, lokale_bygninger, log=log,
                trin=lambda pct, i=i: fremskridt(100 * (min(i, n - 1) + pct / 100) / n),
                afbrudt=afbrudt)
            samlet.append(raekke)
            alle_filer[areal_id] = filer
        except Afbrudt:
            raise
        except Exception as e:
            log(f"  FEJL ved {areal_id}: {e}")
            samlet.append({"id": areal_id, "fejl": str(e)})
    if len(samlet) > 1:
        os.makedirs(valg.ud, exist_ok=True)
        kol = []
        for r in samlet:
            kol += [k for k in r if k not in kol]
        excel.skriv_simpel(os.path.join(valg.ud, f"samlet_arealer_v{VERSION_FIL}.xlsx"), kol, samlet)
    log(f"\nFærdig. Resultater i: {os.path.abspath(valg.ud)}")
    return samlet, alle_filer


# =============================================================================
# INDLÆSNING AF AREALER
# =============================================================================
def arealer_fra_matrikler(df, liste, log=print):
    """liste: [{"id":..., "bfe":...} eller {"id":..., "ejerlav":..., "matrikelnr":...}].
    Poster med samme id lægges sammen til én ejendom."""
    from shapely.ops import unary_union
    grupper = {}
    for post in liste:
        grupper.setdefault(post["id"], []).append(post)
    fe, fn = LAG["matrikel_felt_ejerlav"], LAG["matrikel_felt_nr"]
    for areal_id, poster in grupper.items():
        try:
            dele = [dfm.hent_bfe(df, p["bfe"]) if p.get("bfe")
                    else dfm.hent_matrikel(df, p["ejerlav"], p["matrikelnr"]) for p in poster]
        except Exception as e:   # én fejlende ejendom må ikke stoppe resten
            yield areal_id, None, {"fejl": str(e)}
            continue
        alle, set_ = [], set()
        for o in (o for d in dele for o in d):
            noegle = (o.get(fe), o.get(fn))
            if noegle != (None, None) and noegle in set_:
                continue
            set_.add(noegle)
            alle.append(o)
        log(f"  {areal_id}: {len(alle)} matrikel(er) fundet")
        matrikler = []
        for o in alle:
            tekst = f"{o.get(fn, '?')}, ejerlavskode {o.get(fe, '?')}"
            areal = dfm._registreret(o)
            log(f"    {tekst}" + (f", registreret areal {areal} m²" if areal is not None else ""))
            matrikler.append(tekst)
        yield areal_id, unary_union([o["geometry"] for o in alle]), {
            "matrikler": matrikler, "registreret_areal": dfm.registreret_areal(alle)}


def laes_matrikelliste(sti):
    import csv
    with open(sti, encoding="utf-8-sig", newline="") as f:
        tekst = f.read()
    dialekt = csv.Sniffer().sniff(tekst[:2000], delimiters=";,\t")
    raekker = list(csv.DictReader(tekst.splitlines(), dialect=dialekt))
    raekker = [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items()} for r in raekker]
    kol = set(raekker[0]) if raekker else set()
    har_bfe = "bfe" in kol
    har_mat = {"ejerlav", "matrikelnr"} <= kol
    if "id" not in kol or not (har_bfe or har_mat):
        raise ArealdaekkeFejl("Matrikellisten skal have kolonnen id og enten bfe "
                              "eller ejerlav og matrikelnr.")
    liste = []
    for r in raekker:
        if har_bfe and r.get("bfe"):
            liste.append({"id": r["id"], "bfe": r["bfe"]})
        elif har_mat and r.get("ejerlav"):
            liste.append({"id": r["id"], "ejerlav": r["ejerlav"], "matrikelnr": r["matrikelnr"]})
    return liste


def liste_fra_tekst(bfe="", ejerlav="", matrikelnumre="", navn=""):
    """Indtastning som i v5.9's menu: BFE-numre eller ejerlav + matrikelnumre (komma-
    separeret) bliver til én opgørelse. Returnerer (id, liste)."""
    numre = [n.strip() for n in str(bfe or "").split(",") if n.strip()]
    if numre:
        if not all(n.isdigit() for n in numre):
            raise ArealdaekkeFejl("BFE-nummeret skal være et tal.")
        aid = (navn or "").strip() or "BFE_" + "_".join(numre)
        return aid, [{"id": aid, "bfe": n} for n in numre]
    ejerlav = str(ejerlav or "").strip()
    if ejerlav:
        if not ejerlav.isdigit():
            raise ArealdaekkeFejl("Ejerlavskoden skal være et tal. Brug BFE-nummer, "
                                  "hvis du kun har ejerlavets navn.")
        mn = [n.strip() for n in str(matrikelnumre or "").split(",") if n.strip()]
        if not mn:
            raise ArealdaekkeFejl("Intet matrikelnummer angivet.")
        aid = (navn or "").strip() or f"{ejerlav}_{'_'.join(mn)}"
        return aid, [{"id": aid, "ejerlav": ejerlav, "matrikelnr": n} for n in mn]
    raise ArealdaekkeFejl("Angiv BFE-nummer, ejerlavskode og matrikelnummer, en "
                          "matrikelliste eller et polygonlag.")


# =============================================================================
# KALIBRERING
# =============================================================================
def kalibrering(punkter, grid, k, areal_maske, lag, navne, stamme, log=print):
    """punkter: [(x, y, manuel_klasse)] i EPSG:25832 (kode 1-6 og 9). Gemmer værdier pr.
    punkt og udskriver en krydstabel (manuel klasse mod scriptets klasse)."""
    raekker = []
    for x, y, manuel in punkter:
        if manuel is None:
            continue
        r, c = grid.rowcol(x, y)
        if not (0 <= r < k.shape[0] and 0 <= c < k.shape[1]) or not areal_maske[r, c]:
            continue
        manuel = GAMLE_KODER.get(int(manuel), int(manuel))
        if manuel == 0:
            continue
        rk = {"manuel_klasse": manuel, "script_klasse": int(k[r, c])}
        rk.update({navn: round(float(v[r, c]), 3) for navn, v in lag.items()})
        rk["enig"] = rk["manuel_klasse"] == rk["script_klasse"]
        raekker.append(rk)
    if not raekker:
        log("    Kalibrering: ingen punkter inden for arealet")
        return None
    kol = ["manuel_klasse", "script_klasse"] + list(lag) + ["enig"]
    excel.skriv_simpel(stamme + "_kalibrering.xlsx", kol, raekker)
    kort = {kode: navn.split(" (")[0] for kode, navn in navne.items()}
    m = sorted({r["manuel_klasse"] for r in raekker})
    s = sorted({r["script_klasse"] for r in raekker})
    navn = lambda kd: kort.get(kd, str(kd))
    enighed = 100 * sum(r["enig"] for r in raekker) / len(raekker)
    log(f"\n    Kalibrering: {len(raekker)} punkter, enighed {enighed:.0f} %")
    b = max(len(navn(x)) for x in m + s) + 2
    log("    " + "manuel \\ script".ljust(b + 4) + "".join(navn(x).rjust(b) for x in s))
    for mk in m:
        log("    " + navn(mk).ljust(b + 4) + "".join(
            str(sum(1 for r in raekker if r["manuel_klasse"] == mk and r["script_klasse"] == sk)).rjust(b)
            for sk in s))
    log("\n    Median pr. manuel klasse:")
    log("    " + "".ljust(b + 4) + "".join(n_.rjust(12) for n_ in lag))
    for mk in m:
        log("    " + navn(mk).ljust(b + 4) + "".join(
            f"{np.median([r[n_] for r in raekker if r['manuel_klasse'] == mk]):12.3f}" for n_ in lag))
    return raekker


# =============================================================================
# GENBEREGNING FRA RETTET GEOPACKAGE
# =============================================================================
def genberegn(sti, log=print):
    """Laver Excel-arealfordelingen ud fra en (rettet) GeoPackage-fil og opdaterer
    signaturforklaringen. Returnerer stien til den nye Excel-fil."""
    from shapely.ops import unary_union
    sti = str(sti).strip().strip('"')
    if not os.path.exists(sti):
        raise ArealdaekkeFejl(f"Filen findes ikke: {sti}")
    lag = geo.lagnavne_i_fil(sti)
    if "arealdaekke" not in lag:
        raise ArealdaekkeFejl(f"Laget arealdaekke findes ikke i {os.path.basename(sti)}.")
    areal = [o for o in geo.laes_vektorfil(sti, "arealdaekke")
             if o.get("geometry") is not None and o.get("kode") is not None]
    for o in areal:
        o["kode"] = int(o["kode"])
    om_gl = gpkg.laes_om_opgoerelsen(sti)
    script = str(om_gl.get("Script", ""))
    kd = KLASSER_V50 if "v5.0" in script else KLASSER_V51 if "v5.1" in script else KLASSER
    grp = GRUPPER_V50 if kd is KLASSER_V50 else GRUPPER_V51 if kd is KLASSER_V51 else GRUPPER
    if kd is not KLASSER:
        log(f"  Filen er lavet med {script.split()[-1]} og genberegnes med dens klasser.")
    ukendte = sorted({o["kode"] for o in areal} - set(kd))
    if ukendte:
        log(f"  Bemærk: ukendte koder ignoreres: {ukendte}")
    areal = [o for o in areal if o["kode"] in kd]
    trae = geo.laes_vektorfil(sti, "traedaekke") if "traedaekke" in lag else []   # før v5.5
    naturo = [o for o in geo.laes_vektorfil(sti, "naturorienteret")
              if o.get("geometry") is not None and not o["geometry"].is_empty] \
        if "naturorienteret" in lag else []

    def tal(noegle):
        try:
            v = float(om_gl.get(noegle))
            return None if math.isnan(v) else v
        except (TypeError, ValueError):
            return None

    matrikel_m2 = tal("Matrikel, polygonareal (m²)")
    klasse_m2 = vektor.arealer_pr_kode(areal)
    trae_m2 = tal("Trædække (m²)")
    if trae_m2 is None:
        trae_m2 = (float(unary_union([o["geometry"] for o in trae if o["geometry"] is not None])
                         .intersection(vektor.union(areal)).area) if trae and areal else 0.0)
    kroneareal_m2 = tal("Samlet kroneareal (m²)") or 0.0
    naturo_m2 = 0.0
    if naturo:
        graes = [o for o in areal if o["kode"] == 4]
        if graes:
            naturo_m2 = float(vektor.union(naturo).intersection(vektor.union(graes)).area)
        log(f"  Naturorienteret græs (indtegnet): {excel.dk_tal(naturo_m2)} m² flyttes fra "
            "Grønt til Natur")
    ekstra = ({"Naturelementer i alt": sum(klasse_m2.get(k, 0) for k in NATUR_KODER)}
              if kd is not KLASSER_V50 else None)
    antal = {8: sum(1 for o in areal if o["kode"] == 8)} if kd is KLASSER else None
    fordeling, klasser = excel.lav_tabeller(klasse_m2, trae_m2, matrikel_m2, ekstra, kd, antal, grp)
    try:   # opdatér signaturforklaringen
        stile = {"arealdaekke": stil.qml_stil([k for k in kd if k in klasse_m2],
                                              stil.signatur_navne(kd), rediger=True,
                                              klasser_def=kd)}
        gpkg.gem_stile_i_gpkg(sti, stile)
        log("  Signaturforklaringen er opdateret. Genindlæs laget i QGIS for at se den.")
    except Exception as e:
        log(f"  Bemærk: signaturforklaringen kunne ikke opdateres ({e}). Er filen i "
            "redigeringstilstand i QGIS? Gem, og prøv igen.")
    om = {"Genberegnet": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
          "Grundlag": f"Polygoner i {os.path.basename(sti)} (rettet manuelt i QGIS)",
          "Genberegnet med": f"{SCRIPT_NAVN}",
          "Naturorienteret græs, indtegnet (m²)": round(naturo_m2)}
    om.update({k: v for k, v in om_gl.items() if k not in om})
    stamme = os.path.splitext(sti)[0]
    for endelse in ("_rettet", "_arealdaekke"):          # VKR1_arealdaekke_rettet -> VKR1
        if stamme.endswith(endelse):
            stamme = stamme[: -len(endelse)]
    ud = stamme + "_arealer_rettet.xlsx"
    tot = sum(klasse_m2.values())
    faktor = (matrikel_m2 / tot) if (matrikel_m2 and tot) else 1.0
    excel.skriv_excel(ud, fordeling, klasser, om, {k: v_ * faktor for k, v_ in klasse_m2.items()},
                      trae_m2, grp, kd, titel=os.path.basename(stamme) + " (rettet)",
                      kroneareal_m2=kroneareal_m2, naturorienteret_m2=naturo_m2 * faktor)
    log("  Arealfordeling (rettet, inkl. indtegnet naturorienteret græs):")
    total = float(next(r["Areal (m²)"] for r in fordeling if r["Kategori"] == "I alt"))
    flyt = naturo_m2 * faktor
    for r in fordeling:
        if r["Kategori"] and r["Areal (m²)"] is not None:
            m2 = float(r["Areal (m²)"]) + (-flyt if r["Kategori"] == "Grønt" else
                                           flyt if r["Kategori"] == "Natur" else 0)
            pct = 100 * m2 / total if total else 0.0
            log(f"    {r['Kategori']:<10} {excel.dk_tal(m2):>10} m²  ({excel.dk_tal(pct, 1)} %)")
    log("  Ekstensiv græs indtastes i Excel-filen og er ikke med her.")
    log(f"\n  Gemt: {ud}")
    return ud
