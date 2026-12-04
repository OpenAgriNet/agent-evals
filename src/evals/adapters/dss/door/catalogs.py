"""What the door advertises on `/discover`, built from the mock rows so the
DSS is offered exactly the markets, crops and services the facts cover.

The catalog shells are copied from the DSS repo's mock network
(`tools/mock_network/responses/`, at 6e8084ca)."""

import copy
import json
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import Any

from evals.adapters.dss.door.answers import commodity
from evals.adapters.dss.door.asked import FACILITY_TYPES
from evals.framework.mockdata.mockdata import Capability, MockRow

type Catalog = dict[str, Any]
type Mockdata = Mapping[Capability, list[MockRow]]

TEMPLATES = Path(__file__).parent / "templates"
ADVISORY_TOPICS: Mapping[str, list[str]] = {
    "Crop": ["Crop protection", "Nutrient management", "Crop establishment"],
    "Livestock": ["Animal health", "Animal nutrition"],
    "Scheme": ["Government schemes"],
}


def build_catalogs(mockdata: Mockdata) -> dict[str, list[Catalog]]:
    """Catalogs by the `@type` they answer. Scheme is keyed by its category,
    because the DSS discovers a scheme ask with no `@type`."""

    return {
        "openagrinet:MandiPrice": [mandi_catalog(mockdata["market"])],
        "openagrinet:WeatherObservation": [weather_catalog()],
        "openagrinet:KnowledgeAdvisory": [
            advisory_catalog("Crop"),
            advisory_catalog("Livestock"),
        ],
        "openagrinet:AgricultureFacility": [facility_catalog()],
        "openagrinet:Grievance": template("grievance_discover.json"),
        "Scheme": [advisory_catalog("Scheme")],
    }


def keep_category(catalogs: list[Catalog], category: str | None) -> list[Catalog]:
    """Drops resources not tagged with the asked category, as a real network's
    filter does. Resources with no categories, such as grievance desks, stay."""

    if category is None:
        return catalogs
    filtered = [
        catalog | {"resources": [r for r in catalog["resources"] if is_in(r, category)]}
        for catalog in catalogs
    ]
    return [catalog for catalog in filtered if catalog["resources"]]


def is_in(resource: Mapping[str, Any], category: str) -> bool:
    categories = resource["resourceAttributes"].get("subjectCategories")
    return categories is None or category in categories


def mandi_catalog(rows: list[MockRow]) -> Catalog:
    catalog = template("mandi_discover.json")[0]
    shell = catalog["resources"][0]
    names = market_names(rows)
    catalog["resources"] = [
        mandi_resource(shell, market=market, name=names.get(market), crops=crops)
        for market, crops in crops_by_market(rows).items()
    ]
    return catalog


def crops_by_market(rows: list[MockRow]) -> dict[str, list[str]]:
    markets: dict[str, list[str]] = {}
    for row in rows:
        markets.setdefault(row.when["market"], []).append(row.when["crop"])
    return markets


def market_names(rows: list[MockRow]) -> dict[str, str]:
    """The name the facts give each market. A list of answers is named by
    its first."""

    return {
        row.when["market"]: first(row.then)["market"]["name"]
        for row in rows
        if row.then is not None
    }


def first(facts: Any) -> Any:
    return facts[0] if isinstance(facts, list) else facts


def mandi_resource(
    shell: Catalog, *, market: str, name: str | None, crops: list[str]
) -> Catalog:
    attributes = shell["resourceAttributes"] | {
        "market": {"marketCode": market, "marketName": name or market.title()},
        "supportedCommodities": [commodity(crop) for crop in crops],
    }
    return shell | {
        "id": f"res:mandi-price:market:{market}",
        "resourceAttributes": attributes,
    }


def weather_catalog() -> Catalog:
    catalog = template("weather_discover.json")[0]
    attributes = catalog["resources"][0]["resourceAttributes"]
    attributes["supportedObservationTypes"] = ["Forecast", "Observation"]
    attributes["supportedParameters"] = [
        "Rainfall",
        "Temperature",
        "Humidity",
        "WindSpeed",
        "Alert",
    ]
    return catalog


def advisory_catalog(category: str) -> Catalog:
    catalog = template("advisory_discover.json")[0]
    catalog["id"] = f"cat-advisory-{category.lower()}"
    resource = catalog["resources"][0]
    resource["id"] = f"res:advisory:{category.lower()}"
    resource["resourceAttributes"] |= {
        "subjectCategories": [category],
        "topics": ADVISORY_TOPICS[category],
    }
    return catalog


def facility_catalog() -> Catalog:
    catalog = template("advisory_discover.json")[0]
    return catalog | {
        "id": "cat-agri-facilities",
        "descriptor": {"code": "FACILITY-01", "name": "Agriculture facilities (mock)"},
        "provider": {
            "id": "facility-mock",
            "descriptor": {"name": "Facility register"},
        },
        "resources": [
            {
                "id": "res:facility:on-demand",
                "descriptor": {"code": "FACILITY", "name": "Facilities near a place"},
                "resourceAttributes": {
                    "@context": "https://openagrinet.github.io/network-specs/schema/AgricultureFacility/v0.1/context.jsonld",
                    "@type": "openagrinet:AgricultureFacility",
                    "informationMode": "OnDemand",
                    "subjectCategories": ["Facility"],
                    "languages": ["en"],
                    "supportedFacilityTypes": list(FACILITY_TYPES.values()),
                    "coverageAreas": [
                        {
                            "codeScheme": "ISO-3166-1",
                            "areaCode": "IN",
                            "areaLevel": "Country",
                        }
                    ],
                },
            }
        ],
    }


def template(filename: str) -> list[Catalog]:
    return copy.deepcopy(read_template(filename))


@cache
def read_template(filename: str) -> list[Catalog]:
    body = json.loads((TEMPLATES / filename).read_text(encoding="utf-8"))
    return body["message"]["catalogs"]
