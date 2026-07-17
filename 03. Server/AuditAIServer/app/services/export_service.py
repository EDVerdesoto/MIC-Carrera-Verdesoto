from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.table import Table, TableStyleInfo


EXPORT_HEADERS = (
    "Estado de incidente",
    "Tipo de incidente",
    "Captura del incidente",
    "Observación",
    "Analista",
)


def build_audit_excel(rows):
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Reporte de incidentes"
    worksheet.freeze_panes = "A2"
    worksheet.sheet_view.showGridLines = False

    header_fill = PatternFill("solid", fgColor="F8FAFC")
    header_font = Font(name="Calibri", size=11, bold=True, color="475569")
    header_border = Border(bottom=Side(style="thin", color="CBD5E1"))

    for column, header in enumerate(EXPORT_HEADERS, start=1):
        cell = worksheet.cell(row=1, column=column, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.border = header_border
        cell.alignment = Alignment(vertical="center")

    for row_number, row in enumerate(rows, start=2):
        values = (
            row["incident_status"],
            row["incident_type"],
            row["capture_url"],
            row["observation"],
            row["analyst"],
        )

        for column, value in enumerate(values, start=1):
            cell = worksheet.cell(row=row_number, column=column, value=value)
            cell.alignment = Alignment(vertical="top", wrap_text=column in (3, 4))

        capture_url = row["capture_url"]
        if capture_url and capture_url != "N/A":
            link_cell = worksheet.cell(row=row_number, column=3)
            link_cell.hyperlink = capture_url
            link_cell.style = "Hyperlink"
            link_cell.alignment = Alignment(vertical="top", wrap_text=True)

    last_row = max(1, len(rows) + 1)
    worksheet.row_dimensions[1].height = 24

    if rows:
        table = Table(displayName="ReporteIncidentes", ref=f"A1:E{last_row}")
        table.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
            showColumnStripes=False,
        )
        worksheet.add_table(table)

    for column, width in {"A": 23, "B": 20, "C": 68, "D": 34, "E": 26}.items():
        worksheet.column_dimensions[column].width = width

    worksheet.print_title_rows = "1:1"
    worksheet.page_setup.orientation = "landscape"
    worksheet.page_setup.fitToWidth = 1
    worksheet.sheet_properties.pageSetUpPr.fitToPage = True

    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return output
