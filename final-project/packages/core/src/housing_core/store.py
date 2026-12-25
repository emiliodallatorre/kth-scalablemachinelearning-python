"""Read and write the shared tables in Hopsworks.

Everything needs the HOPSWORKS_API_KEY environment variable, and HOPSWORKS_PROJECT with the
name of our project.
"""

from dataclasses import dataclass

import hopsworks
import pandas as pd
from hopsworks.project import Project

from housing_core.schemas import AREA_AVERAGES, RULE_PASSAGES, VACANCY_SNAPSHOTS

HOST = "eu.hopsable.com"


@dataclass(frozen=True)
class Table:
    name: str
    version: int
    description: str
    schema: dict[str, str]
    # Together with collected_at, these identify a row: uploading it again replaces it.
    key: list[str]


VACANCIES = Table(
    name="vacancy_snapshots",
    version=1,
    description="SSSB vacancies with their leading queue days, one row per snapshot",
    schema=VACANCY_SNAPSHOTS,
    key=["source", "object_number", "published_on"],
)
AVERAGES = Table(
    name="area_averages",
    version=1,
    description="Average queue days published by SSSB per area and type of home",
    schema=AREA_AVERAGES,
    key=["area", "housing_type"],
)
RULES = Table(
    name="rule_passages",
    version=1,
    description="SSSB's queue rules, contract terms and FAQ, split by heading",
    schema=RULE_PASSAGES,
    key=["url", "heading"],
)


def connect() -> Project:
    return hopsworks.login(host=HOST)


def write(project: Project, table: Table, rows: pd.DataFrame) -> None:
    """Add rows to a table, creating it the first time, and wait until they are stored."""
    group = project.get_feature_store().get_or_create_feature_group(
        name=table.name,
        version=table.version,
        description=table.description,
        primary_key=table.key,
        event_time="collected_at",
        online_enabled=False,
    )
    group.insert(rows[list(table.schema)].astype(table.schema), wait=True)


def read(project: Project, table: Table) -> pd.DataFrame:
    group = project.get_feature_store().get_feature_group(table.name, version=table.version)
    return group.read()[list(table.schema)].astype(table.schema)
