"""Turns facts into the `resourceAttributes` a DSS provider answers with.
One function per pack. The facts are already date-resolved."""

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any

from evals.adapters.dss.door.asked import COMMODITY_CODES, FACILITY_TYPES

type Attributes = dict[str, Any]
type FactsToAttributes = Callable[[Mapping[str, Any], Mapping[str, Any]], Attributes]

PRICE_UNITS: Mapping[str, str] = {"quintal": "Rs./Qtl", "kg": "Rs./kg"}
CASE_STATUSES: Mapping[str, str] = {
    "registered": "Registered",
    "under_review": "UnderReview",
    "awaiting_applicant": "AwaitingApplicant",
    "replied": "Replied",
    "resolved": "Resolved",
    "rejected": "Rejected",
    "closed": "Closed",
}
SCHEME_FIELDS: Mapping[str, str] = {
    "summary": "About",
    "benefit": "Benefit",
    "eligibility": "Who can apply",
    "how_to_apply": "How to apply",
    "documents": "Documents needed",
}


def market_answer(facts: Mapping[str, Any], asked: Mapping[str, Any]) -> Attributes:
    market = facts["market"]
    return {
        "@type": "openagrinet:MandiPrice",
        "informationMode": "Direct",
        "subjectCategories": ["Market"],
        "supportedCommodities": [commodity(asked["crop"])],
        "market": {
            "marketCode": asked["market"],
            "marketName": market["name"],
            "district": market["district"],
            "state": market["state"],
        },
        "prices": prices(facts["price"]),
        "arrivalDate": facts["arrival_date"],
        "generatedAt": now_iso(),
        "source": source("Agmarknet (mock)"),
    }


def prices(price: Mapping[str, Any]) -> Attributes:
    named = {"minimum": "min", "maximum": "max", "modal": "modal"}
    return {pack: price[ours] for pack, ours in named.items() if ours in price} | {
        "currency": "INR",
        "unit": PRICE_UNITS[price["unit"]],
    }


def weather_answer(facts: Mapping[str, Any], asked: Mapping[str, Any]) -> Attributes:
    is_observed = facts["kind"] == "observed"
    period = {"startsAt": facts["period"]["from"], "endsAt": facts["period"]["to"]}
    timing = (
        {"observationType": "Observation", "observedAt": facts["period"]["to"]}
        if is_observed
        else {
            "observationType": "Forecast",
            "modelRunAt": facts["issued_at"],
            "validity": period,
        }
    )
    return {
        "@type": "openagrinet:WeatherObservation",
        "informationMode": "Direct",
        "subjectCategories": ["Weather"],
        "generatedAt": facts["issued_at"],
        "parameters": weather_parameters(facts),
        "source": source("IMD Mausamgram (mock)"),
    } | timing


def weather_parameters(facts: Mapping[str, Any]) -> list[Attributes]:
    builders: Mapping[str, Callable[[Any], Attributes]] = {
        "rain_mm": lambda v: parameter("Rainfall", {"sum": v}, "mm"),
        "temp_c": lambda v: parameter(
            "Temperature", {"minimum": v["min"], "maximum": v["max"]}, "Cel"
        ),
        "humidity_pct": lambda v: parameter("Humidity", {"mean": v}, "%"),
        "wind_kmph": lambda v: parameter("WindSpeed", {"mean": v}, "km/h"),
        "alert": lambda v: parameter(
            "Alert", {"instantaneous": v.replace("_", " ").capitalize()}, "1"
        ),
    }
    return [build(facts[key]) for key, build in builders.items() if key in facts]


def parameter(name: str, values: Attributes, unit: str) -> Attributes:
    return {"parameter": name, "values": values, "unit": unit}


def advisory_answer(category: str) -> FactsToAttributes:
    def answer(facts: Mapping[str, Any], asked: Mapping[str, Any]) -> Attributes:
        return advice(
            category,
            topic=asked["topic"],
            messages=facts["points"],
            facts=facts,
        )

    return answer


def scheme_answer(facts: Mapping[str, Any], asked: Mapping[str, Any]) -> Attributes:
    messages = [
        f"{label}: {as_text(facts[key])}"
        for key, label in SCHEME_FIELDS.items()
        if key in facts
    ]
    return advice(
        "Scheme",
        topic=facts["name"],
        messages=messages,
        facts={"source": "Scheme portal (mock)", "issued_at": now_iso()},
    )


def advice(
    category: str, *, topic: str, messages: list[str], facts: Mapping[str, Any]
) -> Attributes:
    language = facts.get("language", "en")
    return {
        "@type": "openagrinet:KnowledgeAdvisory",
        "informationMode": "Direct",
        "subjectCategories": [category],
        "topics": [topic],
        "issuedAt": facts["issued_at"],
        "recommendations": [
            {"message": message, "language": language} for message in messages
        ],
        "source": source(facts["source"]),
    }


def facility_answer(facts: Mapping[str, Any], asked: Mapping[str, Any]) -> Attributes:
    optional = {
        "publicContact": {"telephone": facts["phone"]} if "phone" in facts else None,
        "capacity": capacity(facts["capacity"]) if "capacity" in facts else None,
    }
    return {
        "@type": "openagrinet:AgricultureFacility",
        "informationMode": "Direct",
        "subjectCategories": ["Facility"],
        "facilityType": FACILITY_TYPES[asked["type"]],
        "address": {
            "streetAddress": facts["name"],
            "addressLocality": facts["address"],
            "addressCountry": "IN",
            "extendedAddress": f"{facts['distance_km']} km away",
        },
        "services": [
            {"code": service.upper().replace(" ", "_"), "name": service}
            for service in facts.get("services", [])
        ],
        "source": source("Agriculture facility register (mock)"),
        "lastUpdatedAt": facts["updated_at"],
    } | {key: value for key, value in optional.items() if value is not None}


def capacity(tonnes: Mapping[str, Any]) -> Attributes:
    return {
        "value": tonnes["free_tonnes"],
        "unit": "t",
        "basis": f"free of {tonnes['total_tonnes']} t",
    }


def commodity(crop: str) -> Attributes:
    return {"code": COMMODITY_CODES.get(crop, crop), "name": crop.capitalize()}


def source(name: str) -> Attributes:
    return {"sourceId": name.lower().replace(" ", "-"), "sourceName": name}


def as_text(value: Any) -> str:
    return ", ".join(value) if isinstance(value, list) else str(value)


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")
