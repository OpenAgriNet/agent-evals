"""Reads what the DSS asked for out of its network requests, as plain keys a
mock row can be found by."""

import json
import math
import re
from collections.abc import Mapping, Sequence
from typing import Any

from evals.adapters.dss.door.state import Place
from evals.framework.mockdata.mockdata import MockRow

NEAREST_PLACE_MAX_DEGREES = 0.5
CONTEXT_FRAGMENT = re.compile(r"#(.+)$")
# Read from the request as JSON text, where the quotes come escaped.
CATEGORY_FILTER = re.compile(r'subjectCategories\[\*\] == \\?"(\w+)')

# Agmarknet codes. The DSS echoes the code it was offered, so any stable code
# works; these keep the requests readable.
COMMODITY_CODES: Mapping[str, str] = {
    "wheat": "1",
    "paddy": "2",
    "maize": "4",
    "soybean": "13",
    "cotton": "15",
    "apple": "17",
    "banana": "19",
    "grapes": "22",
    "onion": "23",
    "potato": "24",
    "turmeric": "39",
    "tomato": "78",
    "tapioca": "85",
}
CROPS_BY_CODE = {code: crop for crop, code in COMMODITY_CODES.items()}

FACILITY_TYPES: Mapping[str, str] = {
    "custom_hiring_centre": "CustomHiringCentre",
    "kvk": "KrishiVigyanKendra",
    "warehouse": "Warehouse",
    "soil_testing_lab": "SoilTestingFacility",
}
FACILITY_KINDS_BY_TYPE = {pack: ours for ours, pack in FACILITY_TYPES.items()}

GRIEVANCE_SCHEMES: Mapping[str, str] = {"PM-KISAN": "pm-kisan", "PMFBY": "pmfby"}


def requested_types(body: Mapping[str, Any]) -> list[str]:
    contexts = body.get("context", {}).get("schemaContext") or []
    return [
        found.group(1)
        for context in contexts
        if isinstance(context, str) and (found := CONTEXT_FRAGMENT.search(context))
    ]


def requested_category(body: Mapping[str, Any]) -> str | None:
    """The subject category the discover filter names, if it names one."""

    found = CATEGORY_FILTER.search(json.dumps(body.get("message", {})))
    return found.group(1) if found else None


def selected_attributes(body: Mapping[str, Any]) -> dict[str, Any]:
    resource = body["message"]["contract"]["commitments"][0]["resources"][0]
    return resource["resourceAttributes"]


def market_ask(attributes: Mapping[str, Any]) -> dict[str, Any]:
    code = attributes["supportedCommodities"][0]["code"]
    return {
        "crop": CROPS_BY_CODE.get(code, code),
        "market": attributes["market"]["marketCode"],
    }


def weather_ask(attributes: Mapping[str, Any], places: Sequence[Place]) -> dict:
    district = nearest_district(point_of(attributes), places)
    if attributes.get("observationType") == "Observation":
        return {"district": district, "kind": "observed"}
    return {"district": district}


def facility_ask(attributes: Mapping[str, Any], places: Sequence[Place]) -> dict:
    pack_type = (
        attributes.get("facilityType") or attributes["supportedFacilityTypes"][0]
    )
    return {
        "type": FACILITY_KINDS_BY_TYPE.get(pack_type, pack_type),
        "district": district_of(attributes, places),
    }


def district_of(attributes: Mapping[str, Any], places: Sequence[Place]) -> str | None:
    if "location" in attributes:
        return nearest_district(point_of(attributes), places)
    named = json.dumps(attributes.get("address", {})).lower()
    return next(
        (place["district"] for place in places if place["district"].lower() in named),
        None,
    )


def point_of(attributes: Mapping[str, Any]) -> tuple[float, float]:
    lon, lat = attributes["location"]["geo"]["coordinates"]
    return float(lon), float(lat)


def nearest_district(point: tuple[float, float], places: Sequence[Place]) -> str | None:
    distance, district = min(
        (math.dist(point, place["point"]), place["district"]) for place in places
    )
    return district if distance <= NEAREST_PLACE_MAX_DEGREES else None


def find_row_by_words(
    rows: Sequence[MockRow], attributes: Mapping[str, Any]
) -> MockRow | None:
    """The first row with one of its `match` phrases in the asked topics."""

    asked = json.dumps(
        [attributes.get("topics", []), attributes.get("agricultureSubjects", [])]
    ).lower()
    return next(
        (
            row
            for row in rows
            if any(phrase.lower() in asked for phrase in row.when.get("match", []))
        ),
        None,
    )
