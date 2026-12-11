from io import BytesIO

import pytest
from openpyxl import Workbook

from app.edge_spreadsheet_ingest import _headers_from_row, _validate_headers, inspect_workbook


def test_inspection_reports_headers_without_exposing_row_values():
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Aggregates"
    sheet.append(["Year", "Region", "Approved Total"])
    sheet.append([2024, "North", 125])
    buffer = BytesIO()
    workbook.save(buffer)

    report = inspect_workbook(buffer.getvalue())

    assert report == [{
        "sheet": "Aggregates",
        "rows_after_header": 1,
        "headers": ["Year", "Region", "Approved Total"],
        "pii_header_check": "passed",
    }]


@pytest.mark.parametrize("header", [
    "Owner Name", "Applicant Email", "ID Number", "Property Address",
    "Beneficiary", "Stand Number", "Telephone",
])
def test_potentially_identifying_headers_are_rejected(header):
    with pytest.raises(ValueError):
        _validate_headers([header])


def test_duplicate_headers_are_rejected():
    with pytest.raises(ValueError):
        _validate_headers(["Year", "year"])



def test_trailing_blank_excel_columns_are_ignored():
    assert _headers_from_row(["Year", "Month", "Region", None, "   "]) == [
        "Year", "Month", "Region"
    ]


def test_interior_blank_excel_heading_is_rejected():
    with pytest.raises(ValueError, match="Blank column heading"):
        _headers_from_row(["Year", None, "Region"])
