"""Tests for the Kaufland API client and parsers."""

from __future__ import annotations

import datetime
import json
from pathlib import Path

import pytest

from custom_components.kaufland_angebote_regional import api

FIXTURES = Path(__file__).parent / "fixtures"


def _load_flyer() -> dict:
    return json.loads((FIXTURES / "flyer.json").read_text(encoding="utf-8"))


def _load_flyer_data() -> dict:
    return _load_flyer()["flyer"]


def _load_store_html() -> str:
    return (FIXTURES / "store_page.html").read_text(encoding="utf-8")


def _load_offers_html() -> str:
    return (FIXTURES / "offers.html").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("identifier", "expected"),
    [
        ("DE_de_KDZ1_1980_D51-P", 51),
        ("DE_de_KDZ1_1980_D50", 50),
        ("DE_de_KDZ1_1980_D46-OD", 46),
        ("DE_de_KDZ1_1980_D51-InterI", 51),
        ("DE_de_leaflet1_1980_WW53", 53),
        ("DE_de_KDZ1_1980_D01", 1),
        ("DE_de_KDZ1_1980_D1-P", 1),
        ("DE_de_KDZ1_1980_XX10", None),
        ("invalid", None),
    ],
)
def test_parse_week_from_identifier(identifier: str, expected: int | None) -> None:
    """Calendar weeks are parsed from common identifier suffixes."""
    assert api.parse_week_from_identifier(identifier) == expected


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (datetime.date(2026, 12, 12), 50),  # Saturday, old leaflet week
        (datetime.date(2026, 12, 13), 51),  # Sunday, new leaflet starts
        (datetime.date(2026, 12, 14), 51),  # Monday
        (datetime.date(2026, 12, 20), 52),  # Sunday
        (datetime.date(2026, 12, 27), 53),  # Sunday, ISO year has week 53
        (datetime.date(2027, 1, 3), 1),  # Sunday before ISO week 1
    ],
)
def test_leaflet_week_for_date(day: datetime.date, expected: int) -> None:
    """Kaufland leaflets start on Sunday before the ISO week Monday."""
    assert api.leaflet_week_for_date(day) == expected


def test_parse_identifier() -> None:
    """Identifiers are split into region, store and suffix."""
    assert api.parse_identifier("DE_de_KDZ1_1980_D51-P") == ("KDZ1", "1980", "D51-P")
    assert api.parse_identifier("bad") is None


def test_build_identifier_candidates() -> None:
    """Candidate identifiers include padded, unpadded and -P variants."""
    candidates = api.build_identifier_candidates("KDZ1", "1980", 5)
    assert candidates == [
        "DE_de_KDZ1_1980_D05",
        "DE_de_KDZ1_1980_D05-P",
        "DE_de_KDZ1_1980_D5",
        "DE_de_KDZ1_1980_D5-P",
    ]

    candidates = api.build_identifier_candidates("KDZ1", "1980", 51)
    assert candidates == [
        "DE_de_KDZ1_1980_D51",
        "DE_de_KDZ1_1980_D51-P",
    ]


def test_parse_leaflet_refs_from_store_page() -> None:
    """Leaflet links on the store page become LeafletRef objects."""
    refs = api.parse_leaflet_refs_from_store_page(_load_store_html())
    assert [ref.identifier for ref in refs] == [
        "DE_de_KDZ1_1980_D51-P",
        "DE_de_leaflet2_0_puunn",
        "DE_de_leaflet1_1980_WW53",
    ]
    first = refs[0]
    assert first.region_code == "KDZ1"
    assert first.store_number == "1980"
    assert first.week == 51
    assert (
        first.view_url
        == "https://leaflets.kaufland.com/de-DE/DE_de_KDZ1_1980_D51-P/view/flyer/page/1"
    )
    assert refs[2].week == 53
    assert refs[2].region_code == "leaflet1"


def test_find_leaflet_for_week_filters_region_and_store() -> None:
    """Week lookup requires matching region code and store number."""
    refs = api.parse_leaflet_refs_from_store_page(_load_store_html())

    current = api.find_leaflet_for_week(refs, "KDZ1", "1980", 51)
    assert current is not None
    assert current.identifier == "DE_de_KDZ1_1980_D51-P"

    assert api.find_leaflet_for_week(refs, "KDZ1", "1980", 52) is None
    # WW53 belongs to region "leaflet1", not to KDZ1.
    assert api.find_leaflet_for_week(refs, "KDZ1", "1980", 53) is None
    preview = api.find_leaflet_for_week(refs, "leaflet1", "1980", 53)
    assert preview is not None
    assert preview.identifier == "DE_de_leaflet1_1980_WW53"
    assert api.find_leaflet_for_week(refs, "KDZ1", "1980", 51) is not None
    assert api.find_leaflet_for_week(refs, "KDZ1", "3000", 51) is None


def test_parse_store_name() -> None:
    """The store name is read from the page title."""
    assert api.parse_store_name(_load_store_html()) == "Kaufland Teststadt"
    assert api.parse_store_name("<html><title>Etwas anderes</title></html>") is None


def test_parse_offers_overview() -> None:
    """Offers are parsed from the server-rendered offer overview."""
    offers = api.parse_offers_overview(_load_offers_html())
    assert len(offers) == 2
    assert offers[0]["klNr"] == "02433639"
    assert offers[0]["formattedPrice"] == "5.49"
    assert offers[0]["_category"] == "Kaffee, Tee, Süßwaren, Knabberartikel"
    assert offers[1]["klNr"] == "00372912"
    assert offers[1]["_category"] == "Obst, Gemüse, Pflanzen"

    index = api.index_offers_by_klNr(offers)
    assert set(index) == {"02433639", "00372912"}
    assert len(index["02433639"]) == 1


def test_parse_offers_overview_without_offer_data() -> None:
    """Pages without offer data return an empty list."""
    assert api.parse_offers_overview("<html><body>keine Angebote</body></html>") == []
    assert api.parse_offers_overview(
        "<script>window.SSR = window.SSR || {}; window.SSR['x'] = {broken;</script>"
    ) == []


def test_parse_flyer_offers_merges_prices_and_deduplicates() -> None:
    """Flyer products are deduplicated and merged with prices by klNr."""
    flyer = _load_flyer_data()
    offer_index = api.index_offers_by_klNr(
        api.parse_offers_overview(_load_offers_html())
    )

    offers = api.parse_flyer_offers(flyer, offer_index)
    assert len(offers) == 2

    first = offers[0]
    assert first["product"] == "DALLMAYR Prodomo"
    assert first["title"] == "DALLMAYR Prodomo"
    assert first["price"] == "5,49 €"
    assert first["old_price"] == "9,99 €"
    assert first["regular_price"] == "9,99 €"
    assert first["discount"] == 45
    assert first["discount_percent"] == 45
    assert first["base_price"] == "je 500-g-Packg. · (1 kg = 10.98)"
    assert first["description"] == "gemahlen"
    assert first["unit"] == "je 500-g-Packg."
    assert first["picture_link"] == "https://example.test/images/dallmayr.jpg"
    assert first["category"] == "Kaffee, Tee, Süßwaren, Knabberartikel"
    assert first["product_id"] == "02433639"
    assert first["valid_from"] == "2026-12-13"
    assert first["valid_until"] == "2026-12-19"
    assert first["page"] == 3

    second = offers[1]
    assert second["product"] == "Span. Orangen"
    assert second["price"] == "1,99 €"
    assert second["old_price"] == "3,49 €"
    assert second["discount"] == 42
    assert second["category"] == "Obst, Gemüse, Pflanzen"
    assert second["picture_link"] == "https://example.test/images/orangen.jpg"


def test_parse_flyer_offers_without_price_data() -> None:
    """Without price data all products are kept with an empty price."""
    offers = api.parse_flyer_offers(_load_flyer_data())
    assert len(offers) == 2
    assert offers[0]["price"] == ""
    assert offers[0]["old_price"] == ""
    assert offers[0]["discount"] is None
    assert offers[0]["category"] == "Prospekt"


def test_parse_flyer_offers_handles_missing_product_metadata() -> None:
    """A product link without metadata still produces an offer."""
    flyer = {
        "offerStartDate": "2026-12-13",
        "offerEndDate": "2026-12-19",
        "pages": [
            {
                "number": 4,
                "links": [
                    {
                        "id": "unknown-key",
                        "displayType": "product",
                        "title": "Brot",
                        "productDetails": {"productId": "00012345"},
                    }
                ],
            }
        ],
        "products": {},
    }
    offers = api.parse_flyer_offers(flyer)
    assert len(offers) == 1
    assert offers[0]["product"] == "Brot"
    assert offers[0]["picture_link"] == ""


def test_select_offer_prefers_matching_dates() -> None:
    """The offer matching the flyer validity is preferred."""
    old = {"klNr": "1", "dateFrom": "2026-11-01", "dateTo": "2026-11-07"}
    current = {"klNr": "1", "dateFrom": "2026-12-13", "dateTo": "2026-12-19"}
    assert api._select_offer([old, current], "2026-12-13", "2026-12-19") is current
    assert api._select_offer([old], "2026-12-13", "2026-12-19") is old
    assert api._select_offer([], "2026-12-13", "2026-12-19") is None


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (5.49, "5,49 €"),
        (1, "1,00 €"),
        ("5.49", "5,49 €"),
        ("5,49", "5,49 €"),
        ("10.85", "10,85 €"),
        ("(1 kg = 10.98)", "(1 kg = 10.98)"),
        (None, ""),
        ("", ""),
    ],
)
def test_format_euro(value: object, expected: str) -> None:
    """Prices are formatted in German notation."""
    assert api.format_euro(value) == expected
