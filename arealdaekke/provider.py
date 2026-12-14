# -*- coding: utf-8 -*-
from qgis.core import QgsProcessingProvider

from .algoritmer import (ArealdaekkeAlgoritme, GenberegnAlgoritme, NaturkontekstAlgoritme,
                         TestForbindelseAlgoritme, ikon)
from .parametre import PLUGIN_VERSION as VERSION


class ArealdaekkeProvider(QgsProcessingProvider):
    def loadAlgorithms(self):
        for alg in (ArealdaekkeAlgoritme(), GenberegnAlgoritme(), NaturkontekstAlgoritme(),
                    TestForbindelseAlgoritme()):
            self.addAlgorithm(alg)

    def id(self):
        return "arealdaekke"

    def name(self):
        return "Arealdække"

    def longName(self):
        return f"Arealdække pr. ejendom v{VERSION}"

    def icon(self):
        return ikon()

    def versionInfo(self):
        return VERSION
