import pytest

from drug_safe.ingestion.delimited import parse_delimited

PRODUCT = "PRODUCTID\tPRODUCTNDC\tPROPRIETARYNAME\n"


def test_a_blank_product_ndc_is_rejected_and_counted():
    text = PRODUCT + "1\t0001-0001\tBrand\n" + "2\t\tNoNdc\n" + "\n" + "short\n"
    parsed = parse_delimited(text, "PRODUCTNDC")

    assert parsed.rows == [
        {"PRODUCTID": "1", "PRODUCTNDC": "0001-0001", "PROPRIETARYNAME": "Brand"}
    ]
    assert [item.reason for item in parsed.rejected] == [
        "missing PRODUCTNDC",
        "empty line",
        "column count",
    ]
    assert parsed.rejected[0].line_number == 3


def test_a_header_without_the_required_field_raises():
    with pytest.raises(ValueError, match="PRODUCTNDC"):
        parse_delimited("PRODUCTID\tPROPRIETARYNAME\n1\tBrand\n", "PRODUCTNDC")
