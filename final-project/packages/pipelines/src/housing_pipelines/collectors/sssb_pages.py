"""Collect the average queue days per area and the rule pages from SSSB's website."""

import argparse
import logging
import re
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pandas as pd
from bs4 import BeautifulSoup
from housing_core.features import unit_type
from housing_core.schemas import AREA_AVERAGES, RULE_PASSAGES

from housing_pipelines.collectors.download import download

PAGES_URL = "https://www.sssb.se/en/wp-json/wp/v2/pages"
ATTEMPTS = 10  # keep trying for a while, because this runs only once a week
AREA_TEMPLATE = "templates/template-area.php"
RULE_PAGES = [
    "a-break-in-your-studies",
    "about-the-rent",
    "apartment",
    "book-housing",
    "checklist-before-moving-out",
    "collecting-queue-days",
    "collective-housing",
    "corridor-life",
    "exemption-priority",
    "for-you-with-children",
    "frequently-asked-questions",
    "home-insurance",
    "housing-queue-rules",
    "if-you-receive-an-offer",
    "keys",
    "maximum-tenancy-stay",
    "moving-within-sssb",
    "our-types-of-rental-agreements",
    "paying-rent",
    "step-by-step",
    "study-requirements-student-union-membership",
    "subletting",
    "tenancy-review",
    "termination-of-rental-agreement",
]

log = logging.getLogger(__name__)


def fetch_page_list(client: httpx.Client) -> list[dict]:
    params = {"per_page": 100, "_fields": "slug,link,template,modified_gmt"}
    pages: list[dict] = []
    number = total = 1
    while number <= total:
        new, total = download(
            client, PAGES_URL, parse_page_list, params | {"page": number}, ATTEMPTS
        )
        pages += new
        number += 1
    return pages


def parse_page_list(response: httpx.Response) -> tuple[list[dict], int]:
    return response.json(), int(response.headers["X-WP-TotalPages"])


def fetch_html(client: httpx.Client, page: dict) -> BeautifulSoup:
    return download(client, page["link"], parse_html, attempts=ATTEMPTS)


def parse_html(response: httpx.Response) -> BeautifulSoup:
    html = BeautifulSoup(response.text, "html.parser")
    if html.find("h1") is None:
        raise ValueError(f"No content at {response.url}")
    return html


def clean(text: str) -> str:
    return " ".join(text.split())


def parse_averages(html: BeautifulSoup) -> list[dict]:
    """Read the "Housing facts" table of an area page."""
    title = clean(html.find("h1").get_text())
    table = html.find("table", class_="facts-table")
    period = re.search(r"(\d{4}-\d\d-\d\d) to (\d{4}-\d\d-\d\d)", table.get_text())
    rows = []
    for row in table.find_all("tr", class_="fact-row"):
        housing_type = clean(row.find(class_="desc").get_text())
        if not housing_type:  # the row with the period
            continue
        queue = clean(row.find(class_="queue").get_text())
        average = re.fullmatch(r"(\d+|-) days", queue)
        if average is None:
            raise ValueError(f"Unexpected queue time for {title}: {queue!r}")
        # Hugin and Munin share a page, but their vacancies name them separately.
        for area in title.split(" & "):
            rows.append(
                {
                    "area": area,
                    "housing_type": housing_type,
                    "unit_type": unit_type(housing_type),
                    "homes": int(clean(row.find(class_="number").get_text())),
                    "average_queue_days": None if average[1] == "-" else int(average[1]),
                    "period_start": period[1],
                    "period_end": period[2],
                }
            )
    return rows


def parse_passages(html: BeautifulSoup) -> list[dict]:
    """Split a page into one passage per heading."""
    title = clean(html.find("h1").get_text())
    body = html.body
    for tag in body.find_all(["header", "footer", "nav", "script", "style", "form"]):
        tag.decompose()

    # Mark the headings and separate the blocks, then read the page line by line.
    for heading in body.find_all(re.compile(r"^h[1-6]$")):
        heading.replace_with(f"\n\0{heading.name[1]}{clean(heading.get_text())}\n")
    for item in body.find_all("li"):
        (item.find("p") or item).insert(0, "- ")
    for block in body.find_all(["p", "li", "div", "tr", "td", "br", "section"]):
        block.insert_before("\n")
        block.insert_after("\n")

    path: dict[int, str] = {}
    passages: dict[str, list[str]] = {}
    for line in map(clean, body.get_text().split("\n")):
        if line.startswith("\0"):
            level = int(line[1])
            path = {k: v for k, v in path.items() if k < level}
            if line[2:] != title:
                path[level] = line[2:]
        elif line.strip("- ") and not re.search(r"^Start / |→$", line):  # navigation
            passages.setdefault(" > ".join(path.values()), []).append(line)
    return [
        {"title": title, "heading": heading, "text": "\n".join(lines)}
        for heading, lines in passages.items()
    ]


def save(rows: list[dict], schema: dict[str, str], collected_at: datetime, path: Path) -> None:
    table = pd.DataFrame(rows).assign(source="sssb", collected_at=collected_at)
    table[list(schema)].astype(schema).to_parquet(path, index=False)
    log.info("Saved %d rows to %s", len(table), path)


def collect(client: httpx.Client, output_dir: Path) -> None:
    collected_at = datetime.now(UTC)
    stamp = f"{collected_at:%Y%m%dT%H%M%SZ}"
    output_dir.mkdir(parents=True, exist_ok=True)
    pages = {page["slug"]: page for page in fetch_page_list(client)}

    averages = [
        row | {"url": page["link"]}
        for page in pages.values()
        if page["template"] == AREA_TEMPLATE
        for row in parse_averages(fetch_html(client, page))
    ]
    save(averages, AREA_AVERAGES, collected_at, output_dir / f"sssb-area-averages-{stamp}.parquet")

    missing = set(RULE_PAGES) - set(pages)
    if missing:
        raise ValueError(f"SSSB no longer has these rule pages: {sorted(missing)}")
    passages = [
        row | {"url": pages[slug]["link"], "modified_at": f"{pages[slug]['modified_gmt']}Z"}
        for slug in RULE_PAGES
        for row in parse_passages(fetch_html(client, pages[slug]))
    ]
    save(passages, RULE_PASSAGES, collected_at, output_dir / f"sssb-rules-{stamp}.parquet")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    with httpx.Client(timeout=30, follow_redirects=True) as client:
        collect(client, args.output_dir)


if __name__ == "__main__":
    main()
