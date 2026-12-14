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
        h = QAction(ikon(), "Datafordeler-nøgle ...", self.iface.mainWindow())
        h.triggered.connect(self._noegle)
        self.iface.addPluginToMenu(self.MENU, h)
        self.handlinger.append(h)
        self.iface.addToolBarIcon(self.handlinger[0])

    def _aabn(self, alg_id):
        import processing
        processing.execAlgorithmDialog(alg_id)

    def _noegle(self):
        """Nøglen angives her (skjult indtastning) og ikke som værktøjsparameter, så den
        aldrig står i Processing-loggen eller -historikken."""
        from qgis.PyQt.QtWidgets import QInputDialog, QLineEdit, QMessageBox
        from .algoritmer import apikey_fra, gem_apikey
        status = ("Der er gemt en nøgle." if apikey_fra()
                  else "Der er ikke gemt nogen nøgle.")
        tekst, ok = QInputDialog.getText(
            self.iface.mainWindow(), "Datafordeler-nøgle",
            status + "\n\nIndsæt en ny API-nøgle (gratis på portal.datafordeler.dk).\n"
            "Lad feltet stå tomt og tryk OK for at slette den gemte nøgle.",
            QLineEdit.Password)
        if not ok:
            return
        gem_apikey(tekst)
        QMessageBox.information(self.iface.mainWindow(), "Datafordeler-nøgle",
                                "Nøglen er gemt." if tekst.strip() else "Nøglen er slettet.")

    def unload(self):
        for h in self.handlinger:
            self.iface.removePluginMenu(self.MENU, h)
            self.iface.removeToolBarIcon(h)
        self.handlinger = []
        if self.provider is not None:
            QgsApplication.processingRegistry().removeProvider(self.provider)
            self.provider = None
