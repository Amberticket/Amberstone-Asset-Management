import pytest
from fastapi import HTTPException

from app.api.intelligence import official_domain


def test_manufacturer_source_accepts_official_vendor_domain():
    assert official_domain("Dell", "https://www.dell.com/support/home") == "www.dell.com"
    assert official_domain("Lenovo", "https://pcsupport.lenovo.com/in/en") == "pcsupport.lenovo.com"


def test_manufacturer_source_rejects_lookalike_domain():
    with pytest.raises(HTTPException) as error:
        official_domain("Dell", "https://dell-support.example.com/spec.pdf")
    assert error.value.status_code == 422


def test_manufacturer_source_requires_https():
    with pytest.raises(HTTPException) as error:
        official_domain("HP", "http://support.hp.com/manual.pdf")
    assert error.value.status_code == 422


def test_manufacturer_source_rejects_unrecognized_make():
    with pytest.raises(HTTPException) as error:
        official_domain("Unknown Vendor", "https://example.com/spec.pdf")
    assert error.value.status_code == 422


def test_component_source_requires_exact_recorded_board_model():
    url = "https://www.gigabyte.com/in/Motherboard/B560M-DS3H-AC-rev-1x/sp"
    assert official_domain("Dell", url, "B560M DS3H AC (ASS)") == "www.gigabyte.com"
    with pytest.raises(HTTPException):
        official_domain("Dell", url, "Dell Vostro 3681")
