# -*- coding: utf-8 -*-
"""GeoPackage-filen: lagene arealdaekke, natur, naturorienteret, matrikel og centrum
med QGIS-stile, plus tabellen om_opgoerelsen (metadata til genberegning)."""

import os
import sqlite3

from shapely.geometry import Point

from . import geo, stil
from .parametre import KLASSER, NATUR_NAVNE, SCRIPT_NAVN


def gem_stile_i_gpkg(sti, stile):
    """Gemmer QGIS-stile i GeoPackage-filen (tabellen layer_styles), så lagene
    får farver automatisk, når de åbnes i QGIS."""
    con = sqlite3.connect(sti)
    try:
        geomkol = dict(con.execute(
            "SELECT table_name, column_name FROM gpkg_geometry_columns").fetchall())
        con.execute("""CREATE TABLE IF NOT EXISTS layer_styles (
            id INTEGER PRIMARY KEY AUTOINCREMENT, f_table_catalog TEXT(256),
            f_table_schema TEXT(256), f_table_name TEXT(256),
            f_geometry_column TEXT(256), styleName TEXT(30), styleQML TEXT,
            styleSLD TEXT, useAsDefault BOOLEAN, description TEXT, owner TEXT(30),
            ui TEXT(30), update_time DATETIME DEFAULT CURRENT_TIMESTAMP)""")
        con.execute("""INSERT OR IGNORE INTO gpkg_contents
            (table_name, data_type, identifier, last_change)
            VALUES ('layer_styles', 'attributes', 'layer_styles',
                    strftime('%Y-%m-%dT%H:%M:%fZ','now'))""")
        for lag, qml in stile.items():
            con.execute("DELETE FROM layer_styles WHERE f_table_name = ?", (lag,))
            con.execute("""INSERT INTO layer_styles (f_table_catalog, f_table_schema,
                f_table_name, f_geometry_column, styleName, styleQML, styleSLD,
                useAsDefault, description, owner, ui, update_time)
                VALUES ('', '', ?, ?, ?, ?, '', 1, ?, '', '',
                        strftime('%Y-%m-%dT%H:%M:%fZ','now'))""",
                        (lag, geomkol.get(lag, "geom"), lag, qml, SCRIPT_NAVN))
        con.commit()
    finally:
        con.close()


def skriv_tabel_i_gpkg(sti, navn, kolonner, raekker):
    """Ikke-rumlig tabel i GeoPackage-filen. raekker: lister i kolonnernes rækkefølge."""
    con = sqlite3.connect(sti)
    try:
        con.execute(f'DROP TABLE IF EXISTS "{navn}"')
        con.execute("DELETE FROM gpkg_contents WHERE table_name = ?", (navn,))
        defs = ", ".join(f'"{c}" TEXT' for c in kolonner)
        con.execute(f'CREATE TABLE "{navn}" (fid INTEGER PRIMARY KEY AUTOINCREMENT, {defs})')
        cols = ", ".join(f'"{c}"' for c in kolonner)
        sp = ", ".join("?" for _ in kolonner)
        for r in raekker:
            con.execute(f'INSERT INTO "{navn}" ({cols}) VALUES ({sp})',
                        [None if v is None else str(v) for v in r])
        con.execute("""INSERT INTO gpkg_contents (table_name, data_type, identifier, last_change)
            VALUES (?, 'attributes', ?, strftime('%Y-%m-%dT%H:%M:%fZ','now'))""", (navn, navn))
        con.commit()
    finally:
        con.close()


def laes_om_opgoerelsen(sti):
    """{emne: værdi} fra tabellen om_opgoerelsen; {} hvis den mangler."""
    con = sqlite3.connect(sti)
    try:
        return dict(con.execute('SELECT emne, vaerdi FROM "om_opgoerelsen"').fetchall())
    except sqlite3.Error:
        return {}
    finally:
        con.close()


def ny_fil(sti):
    """Sletter en gammel fil. Er den åben et andet sted (Windows låser filen), tømmes
    den i stedet for alle lag og tabeller, så resultatet bliver det samme."""
    if not os.path.exists(sti):
        return
    try:
        os.remove(sti)
        return
    except OSError:
        pass
    from osgeo import ogr
    ds = ogr.Open(sti, 1)
    if ds is None:
        from .fejl import ArealdaekkeFejl
        raise ArealdaekkeFejl(f"{sti} er åben i et andet program og kan ikke overskrives.")
    for i in reversed(range(ds.GetLayerCount())):
        ds.DeleteLayer(i)
    ds = None
    con = sqlite3.connect(sti)
    try:
        for t in ("layer_styles", "om_opgoerelsen"):
            con.execute(f'DROP TABLE IF EXISTS "{t}"')
            con.execute("DELETE FROM gpkg_contents WHERE table_name = ?", (t,))
        con.commit()
    finally:
        con.close()


def skriv_gpkg(sti, pa, natur, geom, om, log=print):
    ny_fil(sti)
    stile = {}
    if pa:
        geo.skriv_lag(sti, "arealdaekke", pa,
                      [("kode", int), ("klasse", str), ("areal_m2", float)], "Polygon")
        stile["arealdaekke"] = stil.qml_stil([k for k in KLASSER if k in {r["kode"] for r in pa}],
                                             stil.signatur_navne(), rediger=True)
    if natur:
        geo.skriv_lag(sti, "natur", natur,
                      [("kode", int), ("element", str), ("hoejde_m", float),
                       ("krone_m2", float), ("areal_m2", float)], "Polygon")
        stile["natur"] = stil.qml_stil([k for k in NATUR_NAVNE if k in {r["kode"] for r in natur}],
                                       NATUR_NAVNE)
    geo.skriv_lag(sti, "naturorienteret", [], [("beskrivelse", str), ("areal_m2", float)],
                  "Polygon")
    stile["naturorienteret"] = stil.qml_naturorienteret()
    geo.skriv_lag(sti, "matrikel", [{"areal_m2": round(geom.area, 1), "geometry": geom}],
                  [("areal_m2", float)], "MultiPolygon")
    stile["matrikel"] = stil.qml_kontur((30, 30, 30), 0.6)
    c = geom.centroid
    punkt = c if c.within(geom) else geom.representative_point()
    geo.skriv_lag(sti, "centrum", [{"x": round(punkt.x, 1), "y": round(punkt.y, 1),
                                    "geometry": Point(punkt.x, punkt.y)}],
                  [("x", float), ("y", float)], "Point")
    stile["centrum"] = stil.qml_punkt((220, 30, 30))
    try:
        gem_stile_i_gpkg(sti, stile)
    except Exception as e:   # farver er en bekvemmelighed; data er gemt uanset
        log(f"    Bemærk: farver kunne ikke gemmes i GeoPackage ({e})")
    skriv_tabel_i_gpkg(sti, "om_opgoerelsen", ["emne", "vaerdi"], list(om.items()))
