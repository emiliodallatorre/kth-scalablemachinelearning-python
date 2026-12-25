"""Calculations that the pipelines, the model and the app must do in the same way."""

import re


def unit_type(housing_type: str) -> str:
    """Group SSSB's names for types of homes, in Swedish or English, by size.

    SSSB publishes one average for homes with a kitchen and a kitchenette ("pentry").
    """
    name = housing_type.lower()
    if "korridor" in name or "corridor" in name:
        return "corridor room"
    if "kollektiv" in name or "collective" in name:
        return "collective room"
    if "dubblett" in name or "double" in name:
        return "double room"
    rooms = re.match(r"(\d+) (?:rum|rooms?)\b", name)
    if rooms is None:
        raise ValueError(f"Unknown type of home: {housing_type!r}")
    return f"{rooms[1]} room"
