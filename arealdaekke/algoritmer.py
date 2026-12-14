# -*- coding: utf-8 -*-
"""Processing-algoritmerne (Værktøjskasse -> Arealdække).

  Arealdække pr. ejendom        henter data, klassificerer og skriver Excel, GeoPackage
                                og GeoTIFF; lagene lægges i projektet med farver
  Genberegn Excel fra rettet    Excel ud fra polygoner rettet i QGIS (feltet kode) og
  GeoPackage                    indtegnet naturorienteret græs
  Naturkontekst og trædesten    nærmeste habitater, trædestensværdi pr. artsgruppe,
                                ledelinjer og forslag til nye ledelinjer
  Test forbindelsen             viser lag og felter hos Datafordeleren

Beregningsmodulerne importeres først i processAlgorithm, så plugin'et kan indlæses
(og give en forståelig besked), selv om scipy, shapely eller openpyxl mangler.
"""

import os

from qgis.core import (QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFeatureRequest,
                       QgsProcessing, QgsProcessingAlgorithm,
                       QgsProcessingException, QgsProcessingOutputFile,
                       QgsProcessingOutputFolder, QgsProcessingOutputNumber,
                       QgsProcessingParameterBoolean, QgsProcessingParameterDefinition,
                       QgsProcessingParameterFeatureSource, QgsProcessingParameterField,
                       QgsProcessingParameterFile, QgsProcessingParameterFolderDestination,
                       QgsProcessingParameterString, QgsProject, QgsSettings, QgsVectorLayer)
from qgis.PyQt.QtCore import QCoreApplication, QUrl
from qgis.PyQt.QtGui import QIcon

from .parametre import EPSG, SCRIPT_NAVN, VERSION, VERSION_FIL

INDSTILLING_NOEGLE = "arealdaekke/datafordeler_apikey"
LAG_REKKEFOELGE = ["centrum", "matrikel", "naturorienteret", "natur", "arealdaekke"]
KONTEKST_LAG = ["matrikel", "forslag", "bindinger_linjer", "bindinger", "ledelinjer",
                "forbindelser", "buffere", "habitater"]


def tr(tekst):
    return QCoreApplication.translate("Arealdaekke", tekst)


def ikon():
    return QIcon(os.path.join(os.path.dirname(__file__), "icon.svg"))


def tjek_afhaengigheder():
    """Rejser QgsProcessingException med installationsvejledning, hvis noget mangler."""
    mangler = []
    for modul in ("numpy", "scipy", "shapely", "openpyxl", "requests"):
        try:
            __import__(modul)
        except ImportError:
            mangler.append(modul)
    if not mangler:
        import shapely
        if int(shapely.__version__.split(".")[0]) < 2:
            mangler.append("shapely>=2.0")
    if mangler:
        raise QgsProcessingException(
            "Arealdække mangler Python-pakkerne: " + ", ".join(mangler) + ".\n"
            "Windows: åbn 'OSGeo4W Shell' (fra Start-menuen under QGIS) og skriv\n"
            "    python -m pip install " + " ".join(mangler) + "\n"
            "Genstart derefter QGIS.")


def apikey_fra(parameter, husk):
    noegle = (parameter or "").strip()
    s = QgsSettings()
    if noegle and husk:
        s.setValue(INDSTILLING_NOEGLE, noegle)
    return (noegle or os.environ.get("DATAFORDELER_APIKEY", "").strip()
            or str(s.value(INDSTILLING_NOEGLE, "") or "").strip())


def _sti_af(lag):
    return os.path.normcase(os.path.abspath(lag.source().split("|")[0]))


def lag_fra_fil(sti):
    """Projektlag, der kommer fra GeoPackage-filen sti."""
    sti = os.path.normcase(os.path.abspath(sti))
    return [l for l in QgsProject.instance().mapLayers().values()
            if isinstance(l, QgsVectorLayer) and _sti_af(l) == sti]


def fjern_gamle_lag(stier, feedback):
    """Fjerner lag fra en tidligere kørsel af samme ejendom (filen overskrives).
    Stopper, hvis et af dem har ugemte rettelser."""
    for sti in stier:
        lag = lag_fra_fil(sti)
        ugemte = [l.name() for l in lag if l.isEditable() and l.isModified()]
        if ugemte:
            raise QgsProcessingException(
                f"{', '.join(ugemte)} fra {os.path.basename(sti)} har ugemte rettelser. "
                "Gem eller kassér rettelserne, og kør igen. (Vil du beholde rettelserne, "
                "så brug 'Genberegn Excel fra rettet GeoPackage' i stedet.)")
        if lag:
            QgsProject.instance().removeMapLayers([l.id() for l in lag])
            feedback.pushInfo(f"Lag fra tidligere kørsel fjernet fra projektet: "
                              f"{os.path.basename(sti)}")


def indlaes_gpkg(sti, gruppenavn, lagliste=None):
    """Lægger GeoPackage-filens lag i en gruppe øverst i lagpanelet. Stilene i filen
    (farver, rulleliste på kode, automatiske felter) bruges automatisk."""
    projekt = QgsProject.instance()
    rod = projekt.layerTreeRoot()
    gammel = rod.findGroup(gruppenavn)
    if gammel is not None:
        rod.removeChildNode(gammel)
    gruppe = rod.insertGroup(0, gruppenavn)
    for navn in (lagliste or LAG_REKKEFOELGE):
        lag = QgsVectorLayer(f"{sti}|layername={navn}", navn, "ogr")
        if not lag.isValid():
            continue
        projekt.addMapLayer(lag, False)
        gruppe.addLayer(lag)
    return gruppe


# =============================================================================
class ArealdaekkeAlgoritme(QgsProcessingAlgorithm):
    BFE, EJERLAV, MATRIKELNR, NAVN = "BFE", "EJERLAV", "MATRIKELNR", "NAVN"
    MATRIKELLISTE, POLYGONER, ID_FELT = "MATRIKELLISTE", "POLYGONER", "ID_FELT"
    APIKEY, HUSK = "APIKEY", "HUSK_NOEGLE"
    BYGNINGER, KALIBRERING, KAL_FELT = "BYGNINGER", "KALIBRERINGSPUNKTER", "KAL_FELT"
    MELLEMLAG, OTSU, INDLAES, AABN = "GEM_MELLEMLAG", "NDVI_OTSU", "INDLAES", "AABN_MAPPE"
    UD = "UD"

    def __init__(self):
        super().__init__()
        self._filer = {}
        self._indlaes = True
        self._aabn = False

    def name(self):
        return "arealdaekke"

    def displayName(self):
        return tr("Arealdække pr. ejendom")

    def group(self):
        return ""

    def groupId(self):
        return ""

    def icon(self):
        return ikon()

    def shortHelpString(self):
        return tr(
            f"<p>Arealfordeling set oppefra (bygning, befæstet, græs, hæk/bede/bytræer, krat "
            f"og trægrupper, store træer, vand) ud fra åbne data fra Datafordeleren: "
            f"Matriklen, GeoDanmark, Danmarks Højdemodel og GeoDanmark Ortofoto forår.</p>"
            f"<p><b>Angiv ét af:</b> BFE-nummer (står på OIS.dk), ejerlavskode + "
            f"matrikelnummer, en matrikelliste (CSV med id;bfe eller id;ejerlav;matrikelnr) "
            f"eller et polygonlag.</p>"
            f"<p><b>Resultat</b> i <i>resultatmappe/&lt;navn&gt;/</i>: "
            f"&lt;navn&gt;_v{VERSION_FIL}_arealer.xlsx (Arealfordeling med formler og "
            f"lagkagediagram), _arealdaekke.gpkg (lagene arealdaekke, natur, "
            f"naturorienteret, matrikel og centrum med farver), _arealdaekke.tif og "
            f"_log.json. Lagene lægges i projektet.</p>"
            f"<p><b>Ret resultatet:</b> sæt arealdaekke i redigering, vælg klasse i feltet "
            f"<i>kode</i> (rulleliste), tegn naturorienteret græs i laget "
            f"<i>naturorienteret</i>, gem, og kør <i>Genberegn Excel fra rettet "
            f"GeoPackage</i>.</p>"
            f"<p>API-nøgle: gratis på portal.datafordeler.dk. Tomt felt = miljøvariablen "
            f"DATAFORDELER_APIKEY eller den gemte nøgle. 'Husk nøglen' gemmer den i QGIS-"
            f"profilens indstillinger (ukrypteret).</p>"
            f"<p>{SCRIPT_NAVN}. Samme beregning som arealdaekke_v5_9.py.</p>")

    def createInstance(self):
        return ArealdaekkeAlgoritme()

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterString(
            self.BFE, tr("BFE-nummer (flere til samme opgørelse adskilles med komma)"),
            optional=True))
        self.addParameter(QgsProcessingParameterString(
            self.EJERLAV, tr("eller: ejerlavskode (tal, ikke ejerlavets navn)"), optional=True))
        self.addParameter(QgsProcessingParameterString(
            self.MATRIKELNR, tr("   og matrikelnummer (flere i samme ejerlav adskilles med "
                                "komma)"), optional=True))
        self.addParameter(QgsProcessingParameterFile(
            self.MATRIKELLISTE, tr("eller: matrikelliste (CSV; mange ejendomme)"),
            extension="csv", optional=True))
        self.addParameter(QgsProcessingParameterFeatureSource(
            self.POLYGONER, tr("eller: egne arealer (polygonlag)"),
            [QgsProcessing.TypeVectorPolygon], optional=True))
        self.addParameter(QgsProcessingParameterField(
            self.ID_FELT, tr("   felt med arealets navn (tomt = alle polygoner er ét areal)"),
            parentLayerParameterName=self.POLYGONER, optional=True))
        self.addParameter(QgsProcessingParameterString(
            self.NAVN, tr("Navn på resultatet (tomt = BFE_<nummer> eller "
                          "<ejerlav>_<matrikelnr>)"), optional=True))
        self.addParameter(QgsProcessingParameterString(
            self.APIKEY, tr("API-nøgle til Datafordeleren (tom = gemt nøgle eller "
                            "DATAFORDELER_APIKEY)"), optional=True))
        self.addParameter(QgsProcessingParameterBoolean(
            self.HUSK, tr("Husk nøglen på denne computer"), defaultValue=False))
        self.addParameter(QgsProcessingParameterBoolean(
            self.INDLAES, tr("Læg lagene i projektet"), defaultValue=True))
        self.addParameter(QgsProcessingParameterBoolean(
            self.AABN, tr("Åbn resultatmappen bagefter"), defaultValue=False))

        avanceret = [
            QgsProcessingParameterBoolean(
                self.MELLEMLAG, tr("Gem mellemlag (nDSM, NDVI, farvesignaler) til kalibrering"),
                defaultValue=True),
            QgsProcessingParameterBoolean(
                self.OTSU, tr("NDVI-grænse for græs fundet automatisk (Otsu)"),
                defaultValue=False),
            QgsProcessingParameterFeatureSource(
                self.BYGNINGER, tr("Lokalt bygningslag i stedet for GeoDanmark"),
                [QgsProcessing.TypeVectorPolygon], optional=True),
            QgsProcessingParameterFeatureSource(
                self.KALIBRERING, tr("Kalibreringspunkter"),
                [QgsProcessing.TypeVectorPoint], optional=True),
            QgsProcessingParameterField(
                self.KAL_FELT, tr("   felt med manuel klasse"), defaultValue="manuel_klasse",
                parentLayerParameterName=self.KALIBRERING, optional=True,
                type=QgsProcessingParameterField.Numeric),
        ]
        for p in avanceret:
            p.setFlags(p.flags() | QgsProcessingParameterDefinition.FlagAdvanced)
            self.addParameter(p)
        self.addParameter(QgsProcessingParameterFolderDestination(
            self.UD, tr("Resultatmappe")))
        self.addOutput(QgsProcessingOutputFolder("MAPPE", tr("Resultatmappe")))
        self.addOutput(QgsProcessingOutputFile("GPKG", tr("GeoPackage (første ejendom)")))
        self.addOutput(QgsProcessingOutputFile("XLSX", tr("Excel (første ejendom)")))
        self.addOutput(QgsProcessingOutputNumber("ANTAL", tr("Antal ejendomme")))

    # -------------------------------------------------------------------------
    def _geometrier(self, source, context, felt=None):
        """{id: [shapely-geometri, ...]} i EPSG:25832 fra en feature source."""
        from shapely import wkb
        maal = QgsCoordinateReferenceSystem(f"EPSG:{EPSG}")
        tr_ = QgsCoordinateTransform(source.sourceCrs(), maal, context.transformContext())
        ud = {}
        for f in source.getFeatures(QgsFeatureRequest()):
            g = f.geometry()
            if g is None or g.isEmpty():
                continue
            g.transform(tr_)
            noegle = str(f[felt]) if felt else None
            ud.setdefault(noegle, []).append(wkb.loads(bytes(g.asWkb())))
        return ud

    def prepareAlgorithm(self, parameters, context, feedback):
        """Kører i hovedtråden: læser input, finder ejendommenes navne og fjerner lag
        fra en tidligere kørsel af samme ejendom, så filerne kan overskrives."""
        self._indlaes = self.parameterAsBool(parameters, self.INDLAES, context)
        self._aabn = self.parameterAsBool(parameters, self.AABN, context)
        self._ud = self.parameterAsString(parameters, self.UD, context)
        self._bfe = self.parameterAsString(parameters, self.BFE, context)
        self._ejerlav = self.parameterAsString(parameters, self.EJERLAV, context)
        self._matnr = self.parameterAsString(parameters, self.MATRIKELNR, context)
        self._navn = self.parameterAsString(parameters, self.NAVN, context)
        self._liste_sti = self.parameterAsFile(parameters, self.MATRIKELLISTE, context)
        self._polygoner = None
        src = self.parameterAsSource(parameters, self.POLYGONER, context)
        if src is not None:
            felt = self.parameterAsString(parameters, self.ID_FELT, context) or None
            self._polygoner = self._geometrier(src, context, felt)
            if None in self._polygoner:
                navn = (self._navn or src.sourceName() or "areal").strip()
                self._polygoner = {navn: self._polygoner.pop(None)}
        self._bygninger = None
        bsrc = self.parameterAsSource(parameters, self.BYGNINGER, context)
        if bsrc is not None:
            self._bygninger = [g for gs in self._geometrier(bsrc, context).values() for g in gs]
        self._punkter = None
        ksrc = self.parameterAsSource(parameters, self.KALIBRERING, context)
        if ksrc is not None:
            kfelt = self.parameterAsString(parameters, self.KAL_FELT, context) or "manuel_klasse"
            if ksrc.fields().indexOf(kfelt) < 0:
                raise QgsProcessingException(f"Feltet {kfelt} findes ikke i kalibreringslaget.")
            maal = QgsCoordinateReferenceSystem(f"EPSG:{EPSG}")
            tr_ = QgsCoordinateTransform(ksrc.sourceCrs(), maal, context.transformContext())
            self._punkter = []
            for f in ksrc.getFeatures():
                g = f.geometry()
                if g is None or g.isEmpty() or f[kfelt] in (None, ""):
                    continue
                g.transform(tr_)
                pt = g.asPoint()
                self._punkter.append((pt.x(), pt.y(), int(f[kfelt])))

        ids = self._areal_ids()
        fjern_gamle_lag([os.path.join(self._ud, str(i), f"{i}_v{VERSION_FIL}_arealdaekke.gpkg")
                         for i in ids], feedback)
        return True

    def _areal_ids(self):
        from .fejl import ArealdaekkeFejl
        if self._polygoner:
            return list(self._polygoner)
        if self._liste_sti:
            from .koersel import laes_matrikelliste
            try:
                return list(dict.fromkeys(p["id"] for p in laes_matrikelliste(self._liste_sti)))
            except Exception:
                return []
        try:
            from .koersel import liste_fra_tekst
            return [liste_fra_tekst(self._bfe, self._ejerlav, self._matnr, self._navn)[0]]
        except ArealdaekkeFejl:
            return []
        except ImportError:
            return []

    def processAlgorithm(self, parameters, context, feedback):
        tjek_afhaengigheder()
        from . import datafordeler as dfm
        from . import koersel
        from .fejl import Afbrudt, ArealdaekkeFejl

        apikey = apikey_fra(self.parameterAsString(parameters, self.APIKEY, context),
                            self.parameterAsBool(parameters, self.HUSK, context))
        log = feedback.pushInfo
        try:
            df = dfm.Datafordeler(apikey, afbrudt=feedback.isCanceled)
            if self._polygoner:
                from shapely.ops import unary_union
                arealer = [(i, unary_union(gs), {"matrikler": None, "registreret_areal": None})
                           for i, gs in self._polygoner.items()]
                antal = len(arealer)
            elif self._liste_sti:
                liste = koersel.laes_matrikelliste(self._liste_sti)
                antal = len({p["id"] for p in liste})
                arealer = koersel.arealer_fra_matrikler(df, liste, log=log)
            else:
                _, liste = koersel.liste_fra_tekst(self._bfe, self._ejerlav, self._matnr,
                                                   self._navn)
                antal = 1
                arealer = koersel.arealer_fra_matrikler(df, liste, log=log)
            valg = koersel.Valg(
                ud=self._ud, ndvi_otsu=self.parameterAsBool(parameters, self.OTSU, context),
                gem_mellemlag=self.parameterAsBool(parameters, self.MELLEMLAG, context),
                kalibreringspunkter=self._punkter)
            samlet, self._filer = koersel.koer_alle(
                df, arealer, valg, self._bygninger, log=log,
                fremskridt=feedback.setProgress, afbrudt=feedback.isCanceled, antal=antal)
        except Afbrudt:
            raise QgsProcessingException("Afbrudt.")
        except ArealdaekkeFejl as e:
            raise QgsProcessingException(str(e))
        fejl = [r for r in samlet if "fejl" in r]
        for r in fejl:
            feedback.reportError(f"{r['id']}: {r['fejl']}")
        if fejl and not self._filer:
            raise QgsProcessingException("Ingen ejendomme blev beregnet.")
        første = next(iter(self._filer.values()), {})
        return {"MAPPE": self._ud, "GPKG": første.get("gpkg"), "XLSX": første.get("xlsx"),
                "ANTAL": len(self._filer)}

    def postProcessAlgorithm(self, context, feedback):
        """Hovedtråden: lag i projektet og evt. åbn mappen."""
        if self._indlaes:
            for areal_id, filer in self._filer.items():
                if os.path.exists(filer.get("gpkg", "")):
                    indlaes_gpkg(filer["gpkg"], f"{areal_id} (arealdække v{VERSION})")
        if self._aabn and self._ud:
            from qgis.PyQt.QtGui import QDesktopServices
            mappe = (next(iter(self._filer.values()))["mappe"]
                     if len(self._filer) == 1 else self._ud)
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(mappe)))
        return {}


# =============================================================================
class GenberegnAlgoritme(QgsProcessingAlgorithm):
    FIL = "GPKG"

    def __init__(self):
        super().__init__()
        self._sti = None

    def name(self):
        return "genberegn"

    def displayName(self):
        return tr("Genberegn Excel fra rettet GeoPackage")

    def icon(self):
        return ikon()

    def shortHelpString(self):
        return tr(
            "<p>Laver Excel-arealfordelingen (&lt;navn&gt;_arealer_rettet.xlsx) ud fra en "
            "GeoPackage-fil fra <i>Arealdække pr. ejendom</i>, efter at polygonerne er rettet "
            "i QGIS (feltet <i>kode</i>), og naturorienteret græs er tegnet i laget "
            "<i>naturorienteret</i>. Indtegnet naturorienteret græs flyttes fra Grønt til "
            "Natur. Signaturforklaringen opdateres, og lagene i projektet genindlæses.</p>"
            "<p>Filer fra v5.0 og v5.1 genberegnes med deres egne klasser.</p>"
            "<p>Gem dine rettelser først.</p>")

    def createInstance(self):
        return GenberegnAlgoritme()

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFile(
            self.FIL, tr("Rettet GeoPackage (..._arealdaekke.gpkg)"), extension="gpkg"))
        self.addOutput(QgsProcessingOutputFile("XLSX", tr("Excel (rettet)")))

    def prepareAlgorithm(self, parameters, context, feedback):
        self._sti = self.parameterAsFile(parameters, self.FIL, context)
        ugemte = [l.name() for l in lag_fra_fil(self._sti) if l.isEditable() and l.isModified()]
        if ugemte:
            raise QgsProcessingException(
                f"{', '.join(ugemte)} har ugemte rettelser. Gem dem (Ctrl+S), og kør igen.")
        return True

    def processAlgorithm(self, parameters, context, feedback):
        tjek_afhaengigheder()
        from .fejl import ArealdaekkeFejl
        from .koersel import genberegn
        try:
            return {"XLSX": genberegn(self._sti, log=feedback.pushInfo)}
        except ArealdaekkeFejl as e:
            raise QgsProcessingException(str(e))

    def postProcessAlgorithm(self, context, feedback):
        for l in lag_fra_fil(self._sti):        # ny signaturforklaring
            try:
                l.loadDefaultStyle()
                l.triggerRepaint()
                l.emitStyleChanged()
            except Exception:
                pass
        return {}


# =============================================================================
class TestForbindelseAlgoritme(QgsProcessingAlgorithm):
    APIKEY, HUSK = "APIKEY", "HUSK_NOEGLE"

    def name(self):
        return "test_forbindelse"

    def displayName(self):
        return tr("Test forbindelsen til Datafordeleren")

    def icon(self):
        return ikon()

    def shortHelpString(self):
        return tr("<p>Viser tjenesternes lag (bygning, sø, højdemodel, ortofoto) og felterne "
                  "i matrikellaget. Brug den, hvis en kørsel fejler, eller hvis "
                  "Datafordeleren har ændret lagnavne (ret dem i parametre.py).</p>")

    def createInstance(self):
        return TestForbindelseAlgoritme()

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterString(
            self.APIKEY, tr("API-nøgle (tom = gemt nøgle eller DATAFORDELER_APIKEY)"),
            optional=True))
        self.addParameter(QgsProcessingParameterBoolean(
            self.HUSK, tr("Husk nøglen på denne computer"), defaultValue=False))
        self.addOutput(QgsProcessingOutputNumber("OK", tr("1 = alle tjenester svarede")))

    def processAlgorithm(self, parameters, context, feedback):
        tjek_afhaengigheder()
        from . import datafordeler as dfm
        from .fejl import ArealdaekkeFejl
        apikey = apikey_fra(self.parameterAsString(parameters, self.APIKEY, context),
                            self.parameterAsBool(parameters, self.HUSK, context))
        try:
            df = dfm.Datafordeler(apikey, afbrudt=feedback.isCanceled)
        except ArealdaekkeFejl as e:
            raise QgsProcessingException(str(e))
        ok = dfm.test_forbindelse(df, log=feedback.pushInfo)
        return {"OK": 1 if ok else 0}


# =============================================================================
class NaturkontekstAlgoritme(QgsProcessingAlgorithm):
    FIL, APIKEY, HUSK, INDLAES = "GPKG", "APIKEY", "HUSK_NOEGLE", "INDLAES"

    def __init__(self):
        super().__init__()
        self._sti = None
        self._filer = {}
        self._indlaes = True

    def name(self):
        return "naturkontekst"

    def displayName(self):
        return tr("Naturkontekst og trædesten")

    def icon(self):
        return ikon()

    def shortHelpString(self):
        from .kontekst_parametre import ARTSGRUPPER, K, KONTEKST_VERSION
        grupper = "".join(f"<li>{g['navn']}: {g['raekkevidde_m']} m</li>" for g in ARTSGRUPPER)
        return tr(
            "<p>Grundlag for anbefalinger af tiltag, der kan gøre arealet (fx en "
            "campingplads) til en <b>trædesten</b> mellem levesteder i landskabet.</p>"
            "<p><b>Input:</b> GeoPackage-filen fra <i>Arealdække pr. ejendom</i>. Resultatet "
            "lægges i samme mappe: &lt;navn&gt;_naturkontekst_v….xlsx og .gpkg.</p>"
            "<p><b>Excel:</b> nærmeste habitattyper (afstand, retning, antal og areal inden "
            f"for {', '.join(str(b) for b in K['buffere_m'])} m); trædestensværdi pr. "
            "artsgruppe (kildehabitater inden for rækkevidde, adskilte grupper pladsen kan "
            "forbinde, ledelinjer ved skel og relevante trædestenshabitater); forslag til "
            "nye ledelinjer; bindinger på arealet.</p>"
            "<p><b>Kort:</b> habitater, ledelinjer (hække/læhegn/trærækker og skovbryn fra "
            "højdemodellen, diger og vandløb), <i>forslag</i> (stiplet orange: luk hul, ny "
            "linje gennem pladsen, beplant skel), forbindelser til habitatgrupper, buffere "
            "og bindinger.</p>"
            f"<p><b>Artsgrupper og vejledende rækkevidde:</b><ul>{grupper}</ul>"
            "Ret dem i kontekst_parametre.py.</p>"
            "<p>Data: Miljøportalen (åben) og, med API-nøgle, Datafordeleren (skov, søer, "
            "vandløb, højdemodel og ortofoto til hække og læhegn). Uden nøgle bruges kun "
            "Miljøportalen.</p>"
            "<p>Forslag og vurderinger er et beregnet grundlag for din faglige vurdering. "
            "Lys, næringsforhold og arter vurderes i felten.</p>"
            f"<p>Naturkontekst v{KONTEKST_VERSION}.</p>")

    def createInstance(self):
        return NaturkontekstAlgoritme()

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFile(
            self.FIL, tr("Arealdækkets GeoPackage (..._arealdaekke.gpkg)"), extension="gpkg"))
        self.addParameter(QgsProcessingParameterString(
            self.APIKEY, tr("API-nøgle til Datafordeleren (tom = gemt nøgle eller "
                            "DATAFORDELER_APIKEY; uden nøgle kun Miljøportalen)"),
            optional=True))
        self.addParameter(QgsProcessingParameterBoolean(
            self.HUSK, tr("Husk nøglen på denne computer"), defaultValue=False))
        self.addParameter(QgsProcessingParameterBoolean(
            self.INDLAES, tr("Læg lagene i projektet"), defaultValue=True))
        self.addOutput(QgsProcessingOutputFile("XLSX", tr("Excel (naturkontekst)")))
        self.addOutput(QgsProcessingOutputFile("GPKG_UD", tr("GeoPackage (naturkontekst)")))

    def prepareAlgorithm(self, parameters, context, feedback):
        self._sti = self.parameterAsFile(parameters, self.FIL, context)
        self._indlaes = self.parameterAsBool(parameters, self.INDLAES, context)
        mappe = os.path.dirname(os.path.abspath(self._sti))
        gamle = [os.path.join(mappe, f) for f in os.listdir(mappe)
                 if "_naturkontekst_v" in f and f.endswith(".gpkg")] if os.path.isdir(mappe) else []
        fjern_gamle_lag(gamle, feedback)
        return True

    def processAlgorithm(self, parameters, context, feedback):
        tjek_afhaengigheder()
        from . import datafordeler as dfm
        from .fejl import Afbrudt, ArealdaekkeFejl
        from .kontekst import koer_kontekst
        apikey = apikey_fra(self.parameterAsString(parameters, self.APIKEY, context),
                            self.parameterAsBool(parameters, self.HUSK, context))
        try:
            df = dfm.Datafordeler(apikey, afbrudt=feedback.isCanceled) if apikey else None
            if df is None:
                feedback.pushWarning("Ingen API-nøgle: kun Miljøportalens data bruges "
                                     "(ingen skov, søer, vandløb eller hække fra "
                                     "Datafordeleren).")
            self._filer = koer_kontekst(self._sti, df=df, log=feedback.pushInfo,
                                        trin=feedback.setProgress,
                                        afbrudt=feedback.isCanceled)
        except Afbrudt:
            raise QgsProcessingException("Afbrudt.")
        except ArealdaekkeFejl as e:
            raise QgsProcessingException(str(e))
        return {"XLSX": self._filer["xlsx"], "GPKG_UD": self._filer["gpkg"]}

    def postProcessAlgorithm(self, context, feedback):
        if self._indlaes and os.path.exists(self._filer.get("gpkg", "")):
            navn = os.path.basename(self._filer["gpkg"]).split("_naturkontekst_v")[0]
            indlaes_gpkg(self._filer["gpkg"], f"{navn} (naturkontekst)", KONTEKST_LAG)
        return {}
