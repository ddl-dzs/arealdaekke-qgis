# -*- coding: utf-8 -*-
"""QGIS-stile (QML), som gemmes i GeoPackage-filens layer_styles-tabel, så lagene
får farver, signaturforklaring, rulleliste på "kode" og automatiske felter."""

from xml.sax.saxutils import escape

from .parametre import KLASSE_FARVER, KLASSER


def _qml_fyld(rgb):
    farve = f"{rgb[0]},{rgb[1]},{rgb[2]},255"
    return (
        '<layer class="SimpleFill" enabled="1" locked="0" pass="0">'
        '<Option type="Map">'
        f'<Option name="color" type="QString" value="{farve}"/>'
        '<Option name="outline_color" type="QString" value="70,70,70,255"/>'
        '<Option name="outline_style" type="QString" value="solid"/>'
        '<Option name="outline_width" type="QString" value="0.1"/>'
        '<Option name="outline_width_unit" type="QString" value="MM"/>'
        '<Option name="style" type="QString" value="solid"/>'
        '</Option>'
        f'<prop k="color" v="{farve}"/><prop k="outline_color" v="70,70,70,255"/>'
        '<prop k="outline_style" v="solid"/><prop k="outline_width" v="0.1"/>'
        '<prop k="outline_width_unit" v="MM"/><prop k="style" v="solid"/>'
        '</layer>')


def qml_stil(koder, navne, rediger=False, klasser_def=None):
    """QGIS-stil: farver pr. klasse (feltet kode). rediger=True giver rulleliste på
    kode, og klasse og areal_m2 opdateres automatisk ved redigering."""
    kat = "".join(f'<category value="{k}" label="{escape(navne[k])}" symbol="{i}" render="true"/>'
                  for i, k in enumerate(koder))
    sym = "".join(f'<symbol type="fill" name="{i}" alpha="0.85" clip_to_extent="1" '
                  f'force_rhr="0">{_qml_fyld(KLASSE_FARVER[k])}</symbol>'
                  for i, k in enumerate(koder))
    felter = ""
    if rediger:
        kd = klasser_def or KLASSER
        liste = "".join(f'<Option type="Map"><Option type="QString" name="{escape(n)}" '
                        f'value="{k}"/></Option>' for k, n in kd.items())
        udtryk = "CASE " + " ".join(f"WHEN \"kode\" = {k} THEN '{n}'"
                                     for k, n in kd.items()) + " END"
        felter = ('<fieldConfiguration><field name="kode" configurationFlags="None">'
                  '<editWidget type="ValueMap"><config><Option type="Map">'
                  f'<Option type="List" name="map">{liste}</Option>'
                  '</Option></config></editWidget></field></fieldConfiguration>'
                  '<defaults>'
                  f'<default field="klasse" expression="{escape(udtryk, {chr(34): "&quot;"})}" applyOnUpdate="1"/>'
                  '<default field="areal_m2" expression="round($area, 1)" applyOnUpdate="1"/>'
                  '</defaults>')
    return ("<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>"
            '<qgis version="3.34" styleCategories="AllStyleCategories">'
            '<renderer-v2 type="categorizedSymbol" attr="kode" symbollevels="0" '
            'enableorderby="0" forceraster="0">'
            f"<categories>{kat}</categories><symbols>{sym}</symbols>"
            f"</renderer-v2>{felter}</qgis>")


def _qml_ramme(renderer, felter=""):
    return ("<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>"
            '<qgis version="3.34" styleCategories="AllStyleCategories">'
            f"{renderer}{felter}</qgis>")


def _opt(navn, vaerdi):
    return f'<Option name="{navn}" type="QString" value="{vaerdi}"/>'


def qml_kontur(rgb, bredde_mm=0.6):
    lag = ('<layer class="SimpleFill" enabled="1" locked="0" pass="0"><Option type="Map">'
           + _opt("color", "0,0,0,0") + _opt("style", "no")
           + _opt("outline_color", f"{rgb[0]},{rgb[1]},{rgb[2]},255")
           + _opt("outline_style", "solid") + _opt("outline_width", bredde_mm)
           + _opt("outline_width_unit", "MM") + "</Option>"
           f'<prop k="color" v="0,0,0,0"/><prop k="style" v="no"/>'
           f'<prop k="outline_color" v="{rgb[0]},{rgb[1]},{rgb[2]},255"/>'
           f'<prop k="outline_width" v="{bredde_mm}"/><prop k="outline_width_unit" v="MM"/>'
           "</layer>")
    return _qml_ramme('<renderer-v2 type="singleSymbol" symbollevels="0" forceraster="0" '
                      'enableorderby="0"><symbols><symbol type="fill" name="0" alpha="1" '
                      f'clip_to_extent="1" force_rhr="0">{lag}</symbol></symbols></renderer-v2>')


def qml_punkt(rgb, stoerrelse_mm=3.5):
    farve = f"{rgb[0]},{rgb[1]},{rgb[2]},255"
    lag = ('<layer class="SimpleMarker" enabled="1" locked="0" pass="0"><Option type="Map">'
           + _opt("name", "circle") + _opt("color", farve) + _opt("size", stoerrelse_mm)
           + _opt("size_unit", "MM") + _opt("outline_color", "255,255,255,255")
           + _opt("outline_width", "0.4") + _opt("outline_width_unit", "MM") + "</Option>"
           f'<prop k="name" v="circle"/><prop k="color" v="{farve}"/>'
           f'<prop k="size" v="{stoerrelse_mm}"/><prop k="size_unit" v="MM"/>'
           '<prop k="outline_color" v="255,255,255,255"/></layer>')
    return _qml_ramme('<renderer-v2 type="singleSymbol" symbollevels="0" forceraster="0" '
                      'enableorderby="0"><symbols><symbol type="marker" name="0" alpha="1" '
                      f'clip_to_extent="1" force_rhr="0">{lag}</symbol></symbols></renderer-v2>')


def qml_naturorienteret():
    farve = "40,80,30"
    lag = ('<layer class="SimpleFill" enabled="1" locked="0" pass="0"><Option type="Map">'
           + _opt("color", f"{farve},110") + _opt("style", "solid")
           + _opt("outline_color", f"{farve},255") + _opt("outline_style", "solid")
           + _opt("outline_width", "0.5") + _opt("outline_width_unit", "MM") + "</Option>"
           f'<prop k="color" v="{farve},110"/><prop k="outline_color" v="{farve},255"/>'
           '<prop k="outline_width" v="0.5"/><prop k="outline_width_unit" v="MM"/></layer>')
    felter = ('<defaults><default field="areal_m2" expression="round($area, 1)" '
              'applyOnUpdate="1"/></defaults>')
    return _qml_ramme('<renderer-v2 type="singleSymbol" symbollevels="0" forceraster="0" '
                      'enableorderby="0"><symbols><symbol type="fill" name="0" alpha="1" '
                      f'clip_to_extent="1" force_rhr="0">{lag}</symbol></symbols></renderer-v2>',
                      felter)


def signatur_navne(klasser_def=None):
    """Klassenavne til signaturforklaringen (uden arealer fra v5.5)."""
    return dict(klasser_def or KLASSER)


def _linjelag(rgb, bredde_mm, stiplet=False, alpha=255):
    farve = f"{rgb[0]},{rgb[1]},{rgb[2]},{alpha}"
    stil = "dash" if stiplet else "solid"
    return ('<layer class="SimpleLine" enabled="1" locked="0" pass="0"><Option type="Map">'
            + _opt("line_color", farve) + _opt("line_width", bredde_mm)
            + _opt("line_width_unit", "MM") + _opt("line_style", stil)
            + _opt("capstyle", "round") + _opt("joinstyle", "round") + "</Option>"
            f'<prop k="line_color" v="{farve}"/><prop k="line_width" v="{bredde_mm}"/>'
            f'<prop k="line_width_unit" v="MM"/><prop k="line_style" v="{stil}"/>'
            '<prop k="capstyle" v="round"/><prop k="joinstyle" v="round"/></layer>')


def _fyldlag(rgb, alpha=150):
    farve = f"{rgb[0]},{rgb[1]},{rgb[2]},{alpha}"
    kant = f"{rgb[0]},{rgb[1]},{rgb[2]},255"
    return ('<layer class="SimpleFill" enabled="1" locked="0" pass="0"><Option type="Map">'
            + _opt("color", farve) + _opt("style", "solid") + _opt("outline_color", kant)
            + _opt("outline_style", "solid") + _opt("outline_width", "0.3")
            + _opt("outline_width_unit", "MM") + "</Option>"
            f'<prop k="color" v="{farve}"/><prop k="style" v="solid"/>'
            f'<prop k="outline_color" v="{kant}"/><prop k="outline_width" v="0.3"/>'
            '<prop k="outline_width_unit" v="MM"/></layer>')


def qml_kategoriseret(felt, kategorier, geomtype="fill", bredde_mm=0.8, stiplet=False,
                      alpha=150):
    """Kategoriseret stil på et tekstfelt. kategorier: [(værdi, etiket, rgb), ...];
    geomtype "fill" eller "line"."""
    kat = "".join(f'<category value="{escape(v)}" label="{escape(e)}" symbol="{i}" '
                  'render="true"/>' for i, (v, e, _) in enumerate(kategorier))
    sym = ""
    for i, (_, _, rgb) in enumerate(kategorier):
        lag = (_fyldlag(rgb, alpha) if geomtype == "fill"
               else _linjelag(rgb, bredde_mm, stiplet))
        sym += (f'<symbol type="{geomtype}" name="{i}" alpha="1" clip_to_extent="1" '
                f'force_rhr="0">{lag}</symbol>')
    return _qml_ramme(f'<renderer-v2 type="categorizedSymbol" attr="{escape(felt)}" '
                      'symbollevels="0" enableorderby="0" forceraster="0">'
                      f"<categories>{kat}</categories><symbols>{sym}</symbols>"
                      "</renderer-v2>")


def qml_linje(rgb, bredde_mm=1.2, stiplet=False):
    return _qml_ramme('<renderer-v2 type="singleSymbol" symbollevels="0" forceraster="0" '
                      'enableorderby="0"><symbols><symbol type="line" name="0" alpha="1" '
                      f'clip_to_extent="1" force_rhr="0">{_linjelag(rgb, bredde_mm, stiplet)}'
                      '</symbol></symbols></renderer-v2>')
