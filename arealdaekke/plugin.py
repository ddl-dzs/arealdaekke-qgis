# -*- coding: utf-8 -*-
"""Registrerer Processing-udbyderen og en menu (Plugins -> Arealdække)."""

from qgis.core import QgsApplication
from qgis.PyQt.QtWidgets import QAction

from .provider import ArealdaekkeProvider


class ArealdaekkePlugin:
    MENU = "&Arealdække"

    def __init__(self, iface):
        self.iface = iface
        self.provider = None
        self.handlinger = []

    def initProcessing(self):
        self.provider = ArealdaekkeProvider()
        QgsApplication.processingRegistry().addProvider(self.provider)

    def initGui(self):
        self.initProcessing()
        from .algoritmer import ikon
        for tekst, alg in [("Arealdække pr. ejendom ...", "arealdaekke:arealdaekke"),
                           ("Genberegn Excel fra rettet GeoPackage ...", "arealdaekke:genberegn"),
                           ("Naturkontekst og trædesten ...", "arealdaekke:naturkontekst"),
                           ("Test forbindelsen ...", "arealdaekke:test_forbindelse")]:
            h = QAction(ikon(), tekst, self.iface.mainWindow())
            h.triggered.connect(lambda _=False, a=alg: self._aabn(a))
            self.iface.addPluginToMenu(self.MENU, h)
            self.handlinger.append(h)
        self.iface.addToolBarIcon(self.handlinger[0])

    def _aabn(self, alg_id):
        import processing
        processing.execAlgorithmDialog(alg_id)

    def unload(self):
        for h in self.handlinger:
            self.iface.removePluginMenu(self.MENU, h)
            self.iface.removeToolBarIcon(h)
        self.handlinger = []
        if self.provider is not None:
            QgsApplication.processingRegistry().removeProvider(self.provider)
            self.provider = None
