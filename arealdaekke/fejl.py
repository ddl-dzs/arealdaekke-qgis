# -*- coding: utf-8 -*-
"""Fejltyper. Plugin'et må aldrig kalde sys.exit (det lukker QGIS); fejl rejses i
stedet og vises i Processing-loggen."""


class ArealdaekkeFejl(Exception):
    """Fejl, der skal vises for brugeren som en forståelig besked."""


class Afbrudt(ArealdaekkeFejl):
    """Brugeren har trykket Annullér."""
