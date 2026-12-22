"""Tables shared by the pipelines, the model and the app, as column name -> pandas dtype."""

# One row per vacancy per snapshot. The same home can be published again later,
# so a vacancy is identified by object_number and published_on together.
VACANCY_SNAPSHOTS = {
    "source": "string",
    "collected_at": "datetime64[us, UTC]",
    "object_number": "string",
    "published_on": "datetime64[us]",
    "closes_at": "datetime64[us, UTC]",  # missing if the listing page didn't show it
    "address": "string",
    "area": "string",
    "housing_type": "string",  # as published, in Swedish: "Rum i korridor", "1 rum & kök"
    "size_m2": "Float64",
    "floor": "string",  # as published: a number, "Bottenvåning" or "Sutterängvåning"
    "has_elevator": "boolean",
    "monthly_rent_sek": "Int64",
    "properties": "string",  # as published, joined with "; ": "10 mån hyra; Elström ingår"
    "move_in_on": "datetime64[us]",
    "applicants": "Int64",
    "leading_queue_days": "Int64",  # most queue days among applicants; missing without applicants
    "url": "string",
}
