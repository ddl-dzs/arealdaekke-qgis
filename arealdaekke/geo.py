# -*- coding: utf-8 -*-
"""Raster- og vektor-I/O med GDAL/OGR (følger med QGIS).

Erstatter rasterio og geopandas fra kommandolinjeudgaven, så plugin'et kun kræver
det, QGIS selv har med (GDAL, numpy) plus scipy, shapely og openpyxl.
Geometrier håndteres som shapely-objekter i EPSG:25832.
"""

import math
import uuid

import numpy as np
import shapely
from shapely import wkb as _wkb
from osgeo import gdal, ogr, osr

from .parametre import EPSG

gdal.UseExceptions()
ogr.UseExceptions()
osr.UseExceptions()


def srs_25832():
    s = osr.SpatialReference()
    s.ImportFromEPSG(EPSG)
    s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return s


# =============================================================================
# GRID (svarer til rasterio's Affine med attributterne a, c, e, f)
# =============================================================================
class Grid:
    """Nord-op raster: øverste venstre hjørne (c, f), cellestørrelse a (og e = -a)."""

    def __init__(self, minx, maxy, res, bredde, hoejde):
        self.c, self.f, self.a, self.e = float(minx), float(maxy), float(res), -float(res)
        self.bredde, self.hoejde = int(bredde), int(hoejde)

    @property
    def shape(self):
        return (self.hoejde, self.bredde)

    @property
    def gt(self):
        return (self.c, self.a, 0.0, self.f, 0.0, self.e)

    @property
    def bbox(self):
        return (self.c, self.f + self.hoejde * self.e, self.c + self.bredde * self.a, self.f)

    def rowcol(self, x, y):
        return int(math.floor((self.f - y) / self.a)), int(math.floor((x - self.c) / self.a))

    def __repr__(self):
        return f"Grid({self.c}, {self.f}, {self.a}, {self.bredde}x{self.hoejde})"


def lav_grid(bounds, res, buffer):
    minx = math.floor((bounds[0] - buffer) / res) * res
    miny = math.floor((bounds[1] - buffer) / res) * res
    maxx = math.ceil((bounds[2] + buffer) / res) * res
    maxy = math.ceil((bounds[3] + buffer) / res) * res
    bredde = int(round((maxx - minx) / res))
    hoejde = int(round((maxy - miny) / res))
    return Grid(minx, maxy, res, bredde, hoejde)


def _mem_raster(grid, dtype=gdal.GDT_Byte, baand=1):
    ds = gdal.GetDriverByName("MEM").Create("", grid.bredde, grid.hoejde, baand, dtype)
    ds.SetGeoTransform(grid.gt)
    ds.SetProjection(srs_25832().ExportToWkt())
    return ds


def _mem_lag(geoms, felt=None, vaerdier=None):
    """OGR-hukommelseslag med shapely-geometrier (og evt. et heltalsfelt)."""
    ds = ogr.GetDriverByName("Memory").CreateDataSource("")
    lag = ds.CreateLayer("l", srs_25832(), ogr.wkbUnknown)
    if felt:
        lag.CreateField(ogr.FieldDefn(felt, ogr.OFTInteger))
    defn = lag.GetLayerDefn()
    for i, g in enumerate(geoms):
        if g is None or g.is_empty:
            continue
        f = ogr.Feature(defn)
        f.SetGeometry(ogr.CreateGeometryFromWkb(_wkb.dumps(g)))
        if felt:
            f.SetField(felt, int(vaerdier[i]))
        lag.CreateFeature(f)
    return ds, lag


# =============================================================================
# RASTERISERING OG POLYGONISERING
# =============================================================================
def rasteriser(geoms, grid):
    """Bool-maske: celler hvis centrum ligger i en af geometrierne (som rasterio's
    rasterize med all_touched=False)."""
    geoms = [g for g in geoms if g is not None and not g.is_empty]
    if not geoms:
        return np.zeros(grid.shape, dtype=bool)
    ds = _mem_raster(grid)
    _vds, lag = _mem_lag(geoms)
    gdal.RasterizeLayer(ds, [1], lag, burn_values=[1])
    return ds.GetRasterBand(1).ReadAsArray().astype(bool)


def polygoniser_raster(k, maske, grid):
    """[(geometri, værdi), ...] for sammenhængende flader (4-naboskab) af k inden for
    maske (som rasterio.features.shapes)."""
    ds = _mem_raster(grid, gdal.GDT_Int32)
    ds.GetRasterBand(1).WriteArray(k.astype(np.int32))
    mds = _mem_raster(grid)
    mds.GetRasterBand(1).WriteArray(maske.astype(np.uint8))
    vds = ogr.GetDriverByName("Memory").CreateDataSource("")
    lag = vds.CreateLayer("p", srs_25832(), ogr.wkbPolygon)
    lag.CreateField(ogr.FieldDefn("v", ogr.OFTInteger))
    gdal.Polygonize(ds.GetRasterBand(1), mds.GetRasterBand(1), lag, 0, [])
    ud = []
    for f in lag:
        ud.append((_wkb.loads(bytes(f.GetGeometryRef().ExportToWkb())), int(f.GetField(0))))
    return ud


# =============================================================================
# RASTER FRA BYTES (WCS-GeoTIFF og WMS-PNG)
# =============================================================================
def _vsimem(indhold, endelse):
    sti = f"/vsimem/arealdaekke_{uuid.uuid4().hex}{endelse}"
    gdal.FileFromMemBuffer(sti, indhold)
    return sti


def warp_til_grid(indhold, grid, kilde_epsg=EPSG):
    """GeoTIFF-bytes -> float32-array på grid (bilineær), NaN uden data."""
    sti = _vsimem(indhold, ".tif")
    try:
        src = gdal.Open(sti)
        if not src.GetProjection():
            src = gdal.Translate("", src, format="VRT", outputSRS=f"EPSG:{kilde_epsg}")
        nodata = src.GetRasterBand(1).GetNoDataValue()
        dst = _mem_raster(grid, gdal.GDT_Float32)
        b = dst.GetRasterBand(1)
        b.SetNoDataValue(float("nan"))
        b.Fill(float("nan"))
        gdal.Warp(dst, src, resampleAlg="bilinear", srcNodata=nodata, dstNodata=float("nan"))
        return b.ReadAsArray().astype(np.float32)
    finally:
        gdal.Unlink(sti)


def billede_rgb(indhold):
    """PNG/JPEG-bytes -> uint8-array (3, h, w) som PIL's convert("RGB")."""
    sti = _vsimem(indhold, ".img")
    try:
        ds = gdal.Open(sti)
        b1 = ds.GetRasterBand(1)
        if ds.RasterCount == 1 and b1.GetColorTable() is not None:
            ds = gdal.Translate("", ds, format="MEM", rgbExpand="rgb")
        a = ds.ReadAsArray()
        if a.ndim == 2:
            a = np.stack([a, a, a])
        elif a.shape[0] == 2:                 # grå + alfa
            a = np.stack([a[0], a[0], a[0]])
        return np.ascontiguousarray(a[:3]).astype(np.uint8)
    finally:
        gdal.Unlink(sti)


def skriv_tif(sti, data, grid, dtype="uint8", nodata=None, farver=None):
    typ = {"uint8": gdal.GDT_Byte, "float32": gdal.GDT_Float32}[dtype]
    ds = gdal.GetDriverByName("GTiff").Create(sti, data.shape[-1], data.shape[-2], 1, typ,
                                              options=["COMPRESS=DEFLATE"])
    ds.SetGeoTransform(grid.gt)
    ds.SetProjection(srs_25832().ExportToWkt())
    b = ds.GetRasterBand(1)
    if nodata is not None:
        b.SetNoDataValue(nodata)
    if farver:                          # farvetabel før data (krav i GeoTIFF)
        ct = gdal.ColorTable()
        for kode, rgb in farver.items():
            ct.SetColorEntry(int(kode), (*rgb, 255))
        b.SetRasterColorTable(ct)
    b.WriteArray(data.astype(dtype))
    ds.FlushCache()
    ds = None


# =============================================================================
# VEKTORER
# =============================================================================
def _til_25832(geom_ogr, lag_srs):
    """OGR-geometri -> shapely i EPSG:25832. GeoJSON uden CRS (eller angiveligt WGS84
    med UTM-tal) antages at være EPSG:25832, som i kommandolinjeudgaven."""
    g = _wkb.loads(bytes(geom_ogr.ExportToWkb()))
    if lag_srs is None:
        return g
    s = lag_srs.Clone()
    s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    kode = s.GetAuthorityCode(None)
    if kode == str(EPSG):
        return g
    if kode == "4326" and g.bounds[2] > 180:
        return g
    t = osr.CoordinateTransformation(s, srs_25832())
    geom_ogr = geom_ogr.Clone()
    geom_ogr.Transform(t)
    return _wkb.loads(bytes(geom_ogr.ExportToWkb()))


def objekter_fra_ds(ds, lagnavn=None):
    """[{"geometry": shapely, <felter>...}, ...] fra et OGR-datasæt."""
    ud = []
    lagliste = [ds.GetLayerByName(lagnavn)] if lagnavn else \
        [ds.GetLayer(i) for i in range(ds.GetLayerCount())]
    for lag in lagliste:
        if lag is None:
            continue
        srs = lag.GetSpatialRef()
        for f in lag:
            rk = {k: f.GetField(k) for k in f.keys()}
            g = f.GetGeometryRef()
            rk["geometry"] = _til_25832(g, srs) if g is not None else None
            ud.append(rk)
    return ud


def laes_vektor_bytes(indhold):
    """WFS-svar (GeoJSON eller GML) -> liste af objekter. Tom liste ved fejl."""
    sti = _vsimem(indhold, ".gml" if indhold.lstrip()[:1] == b"<" else ".json")
    try:
        try:
            ds = gdal.OpenEx(sti, gdal.OF_VECTOR)
        except RuntimeError:
            return []
        if ds is None:
            return []
        return objekter_fra_ds(ds)
    finally:
        gdal.Unlink(sti)


def laes_vektorfil(sti, lagnavn=None):
    ds = gdal.OpenEx(sti, gdal.OF_VECTOR)
    return objekter_fra_ds(ds, lagnavn)


def lagnavne_i_fil(sti):
    ds = gdal.OpenEx(sti, gdal.OF_VECTOR)
    return [ds.GetLayer(i).GetName() for i in range(ds.GetLayerCount())]


_OGR_TYPE = {int: ogr.OFTInteger, float: ogr.OFTReal, str: ogr.OFTString}


def skriv_lag(sti, lagnavn, raekker, felter, geomtype):
    """Skriver et lag i en GeoPackage. felter: [(navn, int|float|str), ...];
    geomtype: "Polygon", "MultiPolygon" eller "Point". raekker: dicts med "geometry"."""
    drv = ogr.GetDriverByName("GPKG")
    ds = drv.Open(sti, 1) if _findes(sti) else drv.CreateDataSource(sti)
    gt = {"Polygon": ogr.wkbPolygon, "MultiPolygon": ogr.wkbMultiPolygon,
          "Point": ogr.wkbPoint, "LineString": ogr.wkbLineString,
          "MultiLineString": ogr.wkbMultiLineString}[geomtype]
    lag = ds.CreateLayer(lagnavn, srs_25832(), gt, options=["OVERWRITE=YES"])
    for navn, typ in felter:
        lag.CreateField(ogr.FieldDefn(navn, _OGR_TYPE[typ]))
    defn = lag.GetLayerDefn()
    lag.StartTransaction()
    for rk in raekker:
        f = ogr.Feature(defn)
        for navn, typ in felter:
            v = rk.get(navn)
            if v is None or (isinstance(v, float) and math.isnan(v)):
                f.SetFieldNull(navn)
            else:
                f.SetField(navn, typ(v))
        g = rk["geometry"]
        if geomtype == "MultiPolygon" and g.geom_type == "Polygon":
            g = shapely.MultiPolygon([g])
        if geomtype == "MultiLineString" and g.geom_type == "LineString":
            g = shapely.MultiLineString([g])
        f.SetGeometry(ogr.CreateGeometryFromWkb(_wkb.dumps(g)))
        lag.CreateFeature(f)
    lag.CommitTransaction()
    ds = None


def _findes(sti):
    import os
    return os.path.exists(sti)
