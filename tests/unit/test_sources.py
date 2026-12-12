from pathlib import Path

import pytest

from drug_safe.ingestion.sources import get_source, load_sources

ROOT = Path(__file__).resolve().parents[2]
NDC = """
sources:
  - name: fda_ndc_product
    loader: delimited_file
    url: https://example.test/ndc.zip
    filename: product.txt
    delimiter: "\\t"
    required_field: PRODUCTNDC
"""


def test_the_ndc_entry_requires_product_ndc():
    source = get_source((ROOT / "config/sources.yaml").read_text(), "fda_ndc_product")

    assert source.loader == "delimited_file"
    assert source.filename == "product.txt"
    assert source.required_field == "PRODUCTNDC"
    assert source.delimiter == "\t"


def test_an_entry_without_required_field_is_rejected():
    text = """
sources:
  - name: fda_ndc_product
    loader: delimited_file
    url: https://example.test/ndc.zip
    filename: product.txt
"""

    with pytest.raises(ValueError, match="required_field"):
        load_sources(text)


def test_tab_delimiter_is_read_from_the_registry():
    source = load_sources(NDC)[0]

    assert source.delimiter == "\t"
