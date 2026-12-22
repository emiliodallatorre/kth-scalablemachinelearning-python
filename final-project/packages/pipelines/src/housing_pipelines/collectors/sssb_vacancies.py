"""Take snapshots of the vacancies published by SSSB.

SSSB shows the queue days of the leading applicant while a vacancy is open and removes
the vacancy when it closes. The last snapshot before closing is therefore the closest
observation of the queue days that were needed.
"""

import argparse
import gzip
import json
import logging
import re
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pandas as pd
from housing_core.schemas import VACANCY_SNAPSHOTS

WIDGETS_URL = "https://minasidor.sssb.se/widgets/"
LIST_WIDGET = "objektlista@lagenheter"
PAGING_WIDGET = "paginering@lagenheter"
BOOKING_WIDGET = "objektintresse"
STOCKHOLM = ZoneInfo("Europe/Stockholm")
CLOSING_MARGIN = timedelta(minutes=1)
USUAL_CLOSING_HOURS = (10, 16)  # Stockholm time
RETRY_SECONDS = 5

log = logging.getLogger(__name__)

# A vacancy is identified by its object number and publication date.
ClosingTimes = dict[tuple[str, str], datetime]


def fetch_widgets(
    client: httpx.Client, *widgets: str, attempts: int = 3, **params: str
) -> dict:
    """Call the endpoint behind SSSB's own vacancy pages, which answers with JSONP."""
    query = {"callback": "c", "widgets[]": widgets, **params}
    for attempts_left in reversed(range(attempts)):
        try:
            response = client.get(WIDGETS_URL, params=query)
            response.raise_for_status()
            text = response.text.strip()
            return json.loads(text.removeprefix("c(").removesuffix(";").removesuffix(")"))
        except (httpx.HTTPError, ValueError):  # ValueError: an error page instead of JSON
            if attempts_left == 0:
                raise
            time.sleep(RETRY_SECONDS)


def fetch_closing_time(client: httpx.Client, listing: dict) -> datetime | None:
    """Read the closing time, which only the page of the single vacancy shows."""
    refid = listing["detaljUrl"].split("refid=")[1]
    try:
        html = fetch_widgets(client, BOOKING_WIDGET, refid=refid)["html"][BOOKING_WIDGET]
    except (httpx.HTTPError, ValueError) as error:
        log.warning("No closing time for %s: %s", listing["objektNr"], error)
        return None
    match = re.search(r"Kan bokas till (\d{4}-\d\d-\d\d) klockan (\d\d:\d\d)", html)
    if match is None:
        log.warning("No closing time for %s: text not found", listing["objektNr"])
        return None
    local = datetime.fromisoformat(f"{match[1]}T{match[2]}").replace(tzinfo=STOCKHOLM)
    return local.astimezone(UTC)


def parse_listing(listing: dict, collected_at: datetime, closes_at: datetime | None) -> dict:
    # "207 (5st)": the leading applicant has 207 queue days and there are 5 applicants.
    interest = re.fullmatch(r"(\d+) \((\d+)st\)", listing["antalIntresse"])
    if interest is None:
        raise ValueError(f"Unexpected queue format: {listing['antalIntresse']!r}")
    queue_days, applicants = int(interest[1]), int(interest[2])
    return {
        "source": "sssb",
        "collected_at": collected_at,
        "object_number": listing["objektNr"],
        "published_on": datetime.fromisoformat(listing["publiceratDatum"]),
        "closes_at": closes_at,
        "address": listing["adress"],
        "area": listing["omrade"],
        "housing_type": listing["typ"],
        "size_m2": listing["yta"],
        "floor": listing["vaning"],
        "has_elevator": {"Ja": True, "Nej": False}.get(listing["hiss"]),
        "monthly_rent_sek": int(re.sub(r"\s", "", listing["hyra"])),
        "properties": "; ".join(p["beskrivning"] for p in listing["egenskaper"]),
        "move_in_on": datetime.strptime(listing["inflyttningDatum"], "%y%m%d"),
        "applicants": applicants,
        "leading_queue_days": queue_days if applicants else None,
        "url": listing["detaljUrl"].replace("http://", "https://"),
    }


def take_snapshot(client: httpx.Client, output_dir: Path, closing_times: ClosingTimes) -> None:
    """Save the open vacancies as published and as a table, and add new closing times."""
    collected_at = datetime.now(UTC)
    # Enough attempts to use most of the last minute before a closing.
    data = fetch_widgets(client, LIST_WIDGET, PAGING_WIDGET, attempts=10)["data"]
    listings, total = data[LIST_WIDGET], int(data[PAGING_WIDGET]["alla"])
    name = f"sssb-vacancies-{collected_at:%Y%m%dT%H%M%SZ}"

    # Save the raw data first: a parsing error can be fixed later, a missed snapshot can't.
    output_dir.mkdir(parents=True, exist_ok=True)
    with gzip.open(output_dir / f"{name}.json.gz", "wt", encoding="utf-8") as file:
        json.dump(listings, file, ensure_ascii=False)

    if len(listings) != total:
        raise ValueError(f"SSSB reports {total} vacancies but returned {len(listings)}")

    # Find all closing times before parsing, so that a parsing error doesn't hide them.
    for listing in listings:
        key = (listing["objektNr"], listing["publiceratDatum"])
        if key not in closing_times:
            closes_at = fetch_closing_time(client, listing)
            if closes_at is not None:
                closing_times[key] = closes_at

    rows = [
        parse_listing(
            listing,
            collected_at,
            closing_times.get((listing["objektNr"], listing["publiceratDatum"])),
        )
        for listing in listings
    ]

    table = pd.DataFrame(rows, columns=list(VACANCY_SNAPSHOTS)).astype(VACANCY_SNAPSHOTS)
    table.to_parquet(output_dir / f"{name}.parquet", index=False)
    log.info("Saved %d vacancies to %s", len(table), output_dir / f"{name}.parquet")


def collect(client: httpx.Client, output_dir: Path, wait: timedelta) -> None:
    """Take a snapshot now, and another just before closing if that is within `wait`.

    The second one matters most, so it is taken even if the first one fails.
    """
    closing_times: ClosingTimes = {}
    failure = None
    try:
        take_snapshot(client, output_dir, closing_times)
    except Exception as error:
        log.exception("The first snapshot failed")
        failure = error

    now = datetime.now(UTC)
    closings = list(closing_times.values())
    if not closings:
        today = now.astimezone(STOCKHOLM).replace(minute=0, second=0, microsecond=0)
        closings = [today.replace(hour=hour).astimezone(UTC) for hour in USUAL_CLOSING_HOURS]
    upcoming = [t for t in closings if now < t - CLOSING_MARGIN <= now + wait]
    if upcoming:
        target = min(upcoming) - CLOSING_MARGIN
        log.info("Vacancies close at %s, waiting until %s", min(upcoming), target)
        time.sleep((target - now).total_seconds())
        take_snapshot(client, output_dir, closing_times)

    if failure is not None:
        raise failure


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data"))
    parser.add_argument(
        "--wait-minutes",
        type=int,
        default=0,
        help="if vacancies close within this time, wait and take a second snapshot just before",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    with httpx.Client(timeout=15, follow_redirects=True) as client:
        collect(client, args.output_dir, timedelta(minutes=args.wait_minutes))


if __name__ == "__main__":
    main()
