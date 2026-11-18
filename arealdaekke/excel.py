# -*- coding: utf-8 -*-
"""Arealtabeller og Excel-filen (Arealfordeling med formler og lagkagediagram,
Klasser og Om opgørelsen). Tabeller er lister af dicts (ingen pandas)."""

from .parametre import GRUPPER, KATEGORI_FARVER, KLASSER


def dk_tal(x, dec=0):
    tekst = f"{x:,.{dec}f}"
    return tekst.replace(",", "X").replace(".", ",").replace("X", ".")


class Tabel:
    """Minimal tabel: kolonnenavne og rækker (dicts)."""

    def __init__(self, kolonner, raekker):
        self.kolonner, self.raekker = list(kolonner), list(raekker)

    def __iter__(self):
        return iter(self.raekker)

    def __len__(self):
        return len(self.raekker)


def lav_tabeller(klasse_m2, trae_m2, matrikel_m2=None, ekstra_info=None, klasser_def=None,
                 antal=None, grupper=None):
    """Arealfordeling og klassetabel. Arealer skaleres, så summen svarer til
    matriklens polygonareal (polygonerne afviger lidt efter udglatning)."""
    kd_navne = klasser_def or KLASSER
    total_pol = sum(klasse_m2.values())
    faktor = (matrikel_m2 / total_pol) if (matrikel_m2 and total_pol) else 1.0
    total = total_pol * faktor
    m2 = {k: v * faktor for k, v in klasse_m2.items()}

    def pct(x):
        return round(100 * x / total, 1) if total else 0.0

    fordeling = [{"Kategori": navn, "Areal (m²)": round(sum(m2.get(k, 0) for k in koder)),
                  "Andel (%)": pct(sum(m2.get(k, 0) for k in koder)),
                  "Består af": ", ".join(kd_navne[k] for k in koder if k in kd_navne)}
                 for navn, koder in (grupper or GRUPPER)]
    fordeling.append({"Kategori": "I alt", "Areal (m²)": round(total), "Andel (%)": 100.0,
                      "Består af": ""})
    fordeling.append({"Kategori": "", "Areal (m²)": None, "Andel (%)": None, "Består af": ""})
    fordeling.append({"Kategori": "Trædække", "Areal (m²)": round(trae_m2 * faktor),
                      "Andel (%)": pct(trae_m2 * faktor),
                      "Består af": "Alle trækroner (over 1,5 m med top over 3 m), også over "
                                   "befæstet. Lægges ikke sammen med arealfordelingen."})
    antal = antal or {}
    klasser = [{"Klasse": n, "Kode": k, "Areal (m²)": round(m2.get(k, 0)),
                "Andel (%)": pct(m2.get(k, 0)), "Antal træer": antal.get(k)}
               for k, n in kd_navne.items()]
    klasser.append({"Klasse": "I alt", "Kode": None, "Areal (m²)": round(total),
                    "Andel (%)": 100.0})
    for navn, vaerdi in (ekstra_info or {}).items():
        klasser.append({"Klasse": navn, "Kode": None, "Areal (m²)": round(vaerdi * faktor),
                        "Andel (%)": pct(vaerdi * faktor)})
    kol = ["Klasse", "Kode", "Areal (m²)", "Andel (%)"]
    if any(r.get("Antal træer") is not None for r in klasser):
        kol.append("Antal træer")
    return (Tabel(["Kategori", "Areal (m²)", "Andel (%)", "Består af"], fordeling),
            Tabel(kol, klasser))


def skriv_excel(sti, fordeling, klasser, om, klasse_m2_skaleret=None, trae_m2=0.0,
                grupper=None, klasser_def=None, titel="", kroneareal_m2=0.0,
                naturorienteret_m2=0.0):
    """Excel med arket Arealfordeling (formler, indtastningsfelt til ekstensiv græs og
    lagkagediagram), Klasser og Om opgørelsen."""
    from openpyxl import Workbook
    from openpyxl.chart import PieChart, Reference
    from openpyxl.styles import Font, Border, Side, Alignment
    grupper = grupper or GRUPPER
    kd = klasser_def or KLASSER
    m2 = klasse_m2_skaleret or {}
    wb = Workbook()
    ws = wb.active
    ws.title = "Arealfordeling"
    fed = Font(bold=True)
    tynd = Side(style="thin")
    ramme = Border(left=tynd, right=tynd, top=tynd, bottom=tynd)
    ws["A1"] = "Arealfordeling" + (f": {titel}" if titel else "")
    ws["A1"].font = Font(bold=True, size=14)
    ws["A3"] = "Ekstensiv græs / naturgræs (m²)"
    ws["A3"].font = fed
    ws["B3"] = 0
    ws["B3"].border = ramme
    ws["B3"].number_format = "#,##0"
    ws["C3"] = "Indtast arealet. Det trækkes fra græs og lægges til natur."
    # Klasser fra kortet (de værdier, formlerne regner på)
    start_k = 17
    ws.cell(row=start_k - 1, column=1, value="Klasser fra kortet").font = fed
    ws.cell(row=start_k, column=1, value="Klasse").font = fed
    ws.cell(row=start_k, column=2, value="Kode").font = fed
    ws.cell(row=start_k, column=3, value="Areal (m²)").font = fed
    celle_for = {}
    for i, (kode, navn) in enumerate(kd.items(), start=1):
        r = start_k + i
        ws.cell(row=r, column=1, value=navn)
        ws.cell(row=r, column=2, value=kode)
        c = ws.cell(row=r, column=3, value=round(m2.get(kode, 0)))
        c.number_format = "#,##0"
        celle_for[kode] = f"C{r}"
    r_no = start_k + len(kd) + 1
    ws.cell(row=r_no, column=1, value="Naturorienteret græs (indtegnet i QGIS)")
    c = ws.cell(row=r_no, column=3, value=round(naturorienteret_m2))
    c.number_format = "#,##0"
    naturo = f"C{r_no}"
    graes = celle_for.get(4, "0")
    ws["C4"] = (f'=IF(B3+{naturo}>{graes},"Bemærk: ekstensiv og naturorienteret græs er større '
                f'end græsarealet ("&TEXT({graes},"#,##0")&" m²)","")')
    # Arealfordeling med formler
    ws["A6"], ws["B6"], ws["C6"], ws["D6"] = "Kategori", "Areal (m²)", "Andel", "Består af"
    for c in ("A6", "B6", "C6", "D6"):
        ws[c].font = fed
    for i, (navn, koder) in enumerate(grupper):
        r = 7 + i
        led = [celle_for[k] for k in koder if k in celle_for]
        formel = "+".join(led) if led else "0"
        tekst = ", ".join(kd[k] for k in koder if k in kd)
        if navn == "Grønt":
            formel += f"-B3-{naturo}"
            tekst += " (minus ekstensivt og naturorienteret græs)"
        elif navn == "Natur":
            formel += f"+B3+{naturo}"
            tekst += ", ekstensivt og naturorienteret græs"
        ws.cell(row=r, column=1, value=navn)
        ws.cell(row=r, column=2, value="=" + formel).number_format = "#,##0"
        ws.cell(row=r, column=3, value=f"=IF($B$11=0,0,B{r}/$B$11)").number_format = "0.0%"
        ws.cell(row=r, column=4, value=tekst)
    ws["A11"] = "I alt"
    ws["A11"].font = fed
    ws["B11"] = "=SUM(B7:B10)"
    ws["B11"].number_format = "#,##0"
    ws["B11"].font = fed
    ws["C11"] = "=IF($B$11=0,0,1)"
    ws["C11"].number_format = "0.0%"
    ws["A13"] = "Trædække (dækket areal)"
    ws["B13"] = round(trae_m2)
    ws["B13"].number_format = "#,##0"
    ws["C13"] = "=IF($B$11=0,0,B13/$B$11)"
    ws["C13"].number_format = "0.0%"
    ws["D13"] = ("Areal dækket af trækroner (træer med top på matriklen), set oppefra; "
                 "overlap tælles én gang. Lægges ikke sammen med arealfordelingen.")
    ws["A14"] = "Samlet kroneareal"
    ws["B14"] = round(kroneareal_m2)
    ws["B14"].number_format = "#,##0"
    ws["C14"] = "=IF($B$11=0,0,B14/$B$11)"
    ws["C14"].number_format = "0.0%"
    ws["D14"] = ("Summen af alle kronerne (hele kronen, også uden for skellet); overlap tæller "
                 "for hvert træ. Et funktionelt mål for kronerum.")
    # Lagkagediagram
    class LagkageUdenTitel(PieChart):
        """Lagkage uden automatisk titel (Excel viser ellers seriens navn som titel)."""
        def _write(self):
            from openpyxl.xml.functions import Element
            tree = super()._write()
            for el in tree:
                if el.tag.split("}")[-1] == "chart":
                    ns = el.tag[:-len("chart")]
                    el.insert(0, Element(f"{ns}autoTitleDeleted", val="1"))
            return tree

    diagram = LagkageUdenTitel()              # uden titel og etiketter; kun signaturforklaring
    diagram.add_data(Reference(ws, min_col=2, min_row=6, max_row=10), titles_from_data=True)
    diagram.set_categories(Reference(ws, min_col=1, min_row=7, max_row=10))
    diagram.legend.position = "r"
    diagram.height, diagram.width = 9, 13
    from openpyxl.chart.series import DataPoint
    for i, (navn, _) in enumerate(grupper):
        rgb = KATEGORI_FARVER.get(navn)
        if rgb:
            dp = DataPoint(idx=i)
            dp.graphicalProperties.solidFill = "%02X%02X%02X" % rgb
            dp.graphicalProperties.line.solidFill = "FFFFFF"
            diagram.series[0].dPt.append(dp)
    ws.add_chart(diagram, "F2")
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 12
    ws.column_dimensions["D"].width = 60
    for r in range(1, 30):
        ws.cell(row=r, column=4).alignment = Alignment(wrap_text=False)


    def ark_fra_tabel(navn, kolonner, raekker):
        a = wb.create_sheet(navn)
        a.append(list(kolonner))
        for c in a[1]:
            c.font = fed
        for rk in raekker:
            a.append([rk.get(k) for k in kolonner])
        for kol in a.columns:
            bredde = max(len(str(c.value)) if c.value is not None else 0 for c in kol)
            a.column_dimensions[kol[0].column_letter].width = min(max(bredde + 2, 10), 80)

    ark_fra_tabel("Klasser", klasser.kolonner, klasser.raekker)
    ark_fra_tabel("Om opgørelsen", ["Emne", "Værdi"],
                  [{"Emne": k, "Værdi": v} for k, v in om.items()])
    wb.save(sti)


def skriv_simpel(sti, kolonner, raekker):
    """Enkelt ark med overskrifter og rækker (dicts), fx samlet_arealer."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook()
    ws = wb.active
    ws.append(list(kolonner))
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in raekker:
        ws.append([r.get(k) for k in kolonner])
    wb.save(sti)
