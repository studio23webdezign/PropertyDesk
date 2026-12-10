import hashlib

from app.services.edge_file_ingestion import _record_key, _tabular_rows


def test_csv_rows_are_parsed():
    rows = _tabular_rows(b"name,value\nAlpha,12\nBeta,15\n", "csv")
    assert len(rows) == 2
    assert rows[0][2] == {"name": "Alpha", "value": "12"}


def test_row_key_is_deterministic():
    payload = {"street": "Main Road", "number": 4}
    assert _record_key("Sheet1", 2, payload) == _record_key("Sheet1", 2, payload)
    assert len(_record_key("Sheet1", 2, payload)) == 64


def test_unknown_format_is_preserved_without_row_parse():
    assert _tabular_rows(b"binary-data", "qgis") == []
