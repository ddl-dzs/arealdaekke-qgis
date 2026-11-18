# -*- coding: utf-8 -*-
"""Arealdække pr. ejendom - QGIS-plugin.

Beregningsmodulerne (parametre, geo, klassifikation, vektor, excel, gpkg, datafordeler,
koersel) importerer ikke qgis og kan testes direkte med pytest. Kun plugin.py,
provider.py og algoritmer.py bruger QGIS.
"""


def classFactory(iface):  # noqa: N802 (QGIS' navn)
    from .plugin import ArealdaekkePlugin
    return ArealdaekkePlugin(iface)
