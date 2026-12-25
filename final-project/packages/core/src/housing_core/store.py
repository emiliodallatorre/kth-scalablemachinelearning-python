"""The shared tables in Hopsworks.

Set your own key in the HOPSWORKS_API_KEY environment variable.
"""

import os
import tempfile
from dataclasses import dataclass

import hopsworks
import pandas as pd
from hopsworks.project import Project

from housing_core.schemas import AREA_AVERAGES, RULE_PASSAGES, VACANCY_SNAPSHOTS

HOST = "eu.hopsable.com"
PROJECT = "emiliodallatorre"
FEATURE_STORE = "85wke7kf202j"  # this server doesn't name it after the project


@dataclass(frozen=True)
class Table:
    name: str
    version: int
    description: str
    schema: dict[str, str]
    # Together with collected_at, these identify a row: uploading it again replaces it.
    key: list[str]

    @property
    def copy_path(self) -> str:
        return f"Resources/housing/tables/{self.name}_{self.version}.parquet"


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
    # The client doesn't check the server's certificate by default. Jobs inside Hopsworks set
    # REST_ENDPOINT and use an internal address without a public certificate.
    outside = "REST_ENDPOINT" not in os.environ
    return hopsworks.login(host=HOST, project=PROJECT, hostname_verification=outside)


def write(project: Project, table: Table, rows: pd.DataFrame) -> None:
    """Add rows to a table, creating it the first time. Only works inside Hopsworks."""
    group = project.get_feature_store(FEATURE_STORE).get_or_create_feature_group(
        name=table.name,
        version=table.version,
        description=table.description,
        primary_key=table.key,
        event_time="collected_at",
        online_enabled=False,
        statistics_config=False,
    )
    if group.id and group.statistics_config.enabled:
        group.statistics_config = False
        group.update_statistics_config()
    group.insert(rows[list(table.schema)].astype(table.schema), wait=True)


def read(project: Project, table: Table) -> pd.DataFrame:
    """Read a whole table, from anywhere.

    The tables themselves can only be reached inside Hopsworks, so this downloads the copy that
    is saved there after every upload.
    """
    with tempfile.TemporaryDirectory() as folder:
        path = project.get_dataset_api().download(table.copy_path, folder, overwrite=True)
        return pd.read_parquet(path).astype(table.schema)
