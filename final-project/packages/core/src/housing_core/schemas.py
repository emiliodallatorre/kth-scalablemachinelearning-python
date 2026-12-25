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

# The average queue days that SSSB publishes per area, one row per type of home.
# They cover the whole period, so they can include vacancies used for evaluation.
AREA_AVERAGES = {
    "source": "string",
    "collected_at": "datetime64[us, UTC]",
    "area": "string",  # same names as in VACANCY_SNAPSHOTS
    "housing_type": "string",  # as published, in English: "1 room & kitchen/kitchenette"
    "unit_type": "string",  # from housing_core.features.unit_type, to join with vacancies
    "homes": "Int64",
    "average_queue_days": "Int64",  # missing where SSSB shows "-"
    "period_start": "datetime64[us]",
    "period_end": "datetime64[us]",
    "url": "string",
}

# SSSB's queue rules, contract terms and FAQ, one row per heading, for the chat agent.
RULE_PASSAGES = {
    "source": "string",
    "collected_at": "datetime64[us, UTC]",
    "modified_at": "datetime64[us, UTC]",  # when SSSB last changed the page
    "url": "string",
    "title": "string",
    "heading": "string",  # "Book housing > Can I prioritize my bookings?"; empty for an intro
    "text": "string",
}
