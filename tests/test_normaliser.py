"""Tests for Hindi number-word, unit, and Devanagari script normalisation."""

import pytest

from app.pipeline.numbers_hi import normalize_hindi_numbers, normalize_text
from app.pipeline.translit import canonical_unit, devanagari_to_roman, normalize_digits


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("dedh sau", "150"),
        ("sawa do sau", "225"),
        ("pachees", "25"),
        ("dhai sau", "250"),
        ("sadhe teen sau", "350"),
        ("paune do sau", "175"),
        ("do sau pachas", "250"),
        ("ek hazar do sau", "1200"),
        ("aadha kilo aata", "0.5 kilo aata"),
        ("pao kilo paneer", "0.25 kilo paneer"),
        ("dedh kilo cheeni", "1.5 kilo cheeni"),
        ("sawa kilo chawal", "1.25 kilo chawal"),
    ],
)
def test_hindi_number_words(raw: str, expected: str) -> None:
    assert normalize_hindi_numbers(raw) == expected


def test_devanagari_digits_and_script_normalisation() -> None:
    assert normalize_digits("रमेश ने २०० दिये") == "रमेश ने 200 दिये"
    roman = devanagari_to_roman("रमेश ने २०० दिये")
    assert "ramesh" in roman.lower()
    assert "200" in roman

    deva_norm = normalize_text("इमरान: डेढ़ किलो चीनी और दो पैकेट मैगी")
    assert "1.5 kg" in deva_norm
    assert "2 packet" in deva_norm
    assert "cheenee" in deva_norm


def test_full_sentence_normalisation_examples() -> None:
    out = normalize_text("Ramesh ne dedh sau diye aur sawa do sau ka saman udhaar")
    assert out == "Ramesh ne 150 diye aur 225 ka saman udhaar"

    out_units = normalize_text("bhaiya 2 kilo aata aur ek tel bhej do, pachees rupaye ka biscuit")
    assert out_units == "bhaiya 2 kg aata aur 1 tel bhej do, 25 rupaye ka biscuit"

    assert canonical_unit("किलो") == "kg"
    assert canonical_unit("pkts") == "packet"
    assert canonical_unit("ltr") == "litre"
