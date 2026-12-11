from io import BytesIO

from openpyxl import Workbook

from app.edge_attachment_inspect import detect_format, inspect_content, inspect_csv, inspect_xlsx


def test_xlsx_inspection_reports_structure_without_cell_values():
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Approvals"
    sheet.append(["Year", "Month", "Region", "Approved"])
    sheet.append([2025, "February", "North", 73])
    buffer = BytesIO()
    workbook.save(buffer)

    result = inspect_xlsx(buffer.getvalue())

    assert result["format"] == "XLSX"
    assert result["sheets"][0]["rows_after_header"] == 1
    assert result["sheets"][0]["headers"] == ["Year", "Month", "Region", "Approved"]
    assert "North" not in str(result)


def test_xlsx_inspection_flags_identifying_headers():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Owner Name", "Erf Number"])
    sheet.append(["Example", "123"])
    buffer = BytesIO()
    workbook.save(buffer)

    result = inspect_xlsx(buffer.getvalue())

    assert result["sheets"][0]["sensitive_headers"] == ["Owner Name", "Erf Number"]
    assert all(item["header_requires_privacy_review"] for item in result["sheets"][0]["column_profiles"])


def test_csv_inspection_profiles_columns_without_returning_values():
    result = inspect_csv(b"Year,Region,Approvals\n2025,North,73\n2025,South,42\n")

    assert result["rows_after_header"] == 2
    assert result["headers"] == ["Year", "Region", "Approvals"]
    assert "North" not in str(result)


def test_format_detection_uses_file_extension_for_unspecified_catalogue_format():
    resource = {"metadata": {"format": "", "download_url": "https://datasets.edge.durban/file/report.pdf"}}

    assert detect_format(resource, b"") == "PDF"


def test_format_detection_uses_magic_bytes_when_extension_is_missing():
    resource = {"metadata": {"format": "", "download_url": "https://datasets.edge.durban/file"}}

    assert detect_format(resource, b"%PDF-1.7") == "PDF"


def test_xlsx_inspection_bounds_oversized_declared_worksheet(monkeypatch):
    import openpyxl

    class FakeSheet:
        title = "Oversized"
        max_row = 999_999
        max_column = 16_384

        def iter_rows(self, **kwargs):
            assert kwargs["max_row"] == 5_001
            assert kwargs["max_col"] == 256
            return iter([("Year", "Count"), (2025, 12)])

    class FakeWorkbook:
        worksheets = [FakeSheet()]

        def close(self):
            pass

    monkeypatch.setattr(openpyxl, "load_workbook", lambda *args, **kwargs: FakeWorkbook())

    result = inspect_xlsx(b"not-used-by-mocked-loader")
    sheet = result["sheets"][0]

    assert sheet["rows_after_header"] == 1
    assert sheet["rows_after_header_scanned"] == 1
    assert sheet["scan_truncated"] is True
    assert sheet["declared_max_row"] == 999_999
    assert sheet["declared_max_column"] == 16_384

