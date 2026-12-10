from pathlib import Path

from app.backend.scripts.extract_invoices import analyze_document, iter_documents


SAMPLES = Path(__file__).resolve().parents[4] / "docs" / "sample-invoices"

EXPECTED = {
    "NSS-2026-1148": ("USD", "6564.19", "6564.19"),
    "HCS-2026-11032": ("USD", "1175.00", "1175.00"),
    "BPC-EXP-2026-209": ("EUR", "3420.20", "2420.20"),
    "RFL-2026-8041": ("USD", "1146.60", "1146.60"),
    "MFW-2026-003": ("CAD", "15120.00", "15120.00"),
}


def test_all_native_sample_formats():
    documents = iter_documents(SAMPLES)
    grouped = {}
    for path in documents:
        document_results = analyze_document(path)
        if isinstance(document_results, list):
            results = document_results
        else:
            results = [document_results]
        for result in results:
            number = result["invoice_number"]
            assert number in EXPECTED, (path, result)
            assert not result["warnings"], (path, result)
            grouped[number] = result

    assert set(grouped) == set(EXPECTED)

    for number, expected in EXPECTED.items():
        result = grouped[number]
        actual = (result["currency"], result["invoice_total"], result["balance_due"])
        assert actual == expected


def test_bpc_preserves_invoice_and_balance_difference():
    path = SAMPLES / "unstructured" / "03_international_goods_ocr_style.txt"
    result = analyze_document(path)
    assert result["currency"] == "EUR"
    assert result["invoice_total"] == "3420.20"
    assert result["balance_due"] == "2420.20"
