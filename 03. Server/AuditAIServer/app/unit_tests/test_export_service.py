from xml.etree import ElementTree
from zipfile import ZipFile

from app.services.export_service import build_audit_excel


SPREADSHEET_NAMESPACE = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def test_export_uses_only_the_table_autofilter():
    output = build_audit_excel([
        {
            "incident_status": "INCIDENT",
            "incident_type": "Tomate",
            "capture_url": "https://example.com/capture.jpg",
            "observation": "Muestra de prueba",
            "analyst": "Auditor",
        }
    ])

    with ZipFile(output) as archive:
        worksheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
        table = ElementTree.fromstring(archive.read("xl/tables/table1.xml"))

    namespace = {"main": SPREADSHEET_NAMESPACE}

    assert worksheet.find("main:autoFilter", namespace) is None

    table_filter = table.find("main:autoFilter", namespace)
    assert table_filter is not None
    assert table_filter.attrib["ref"] == "A1:E2"
    assert table.attrib["ref"] == "A1:E2"
