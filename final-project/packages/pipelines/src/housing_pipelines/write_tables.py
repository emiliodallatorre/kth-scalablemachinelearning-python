"""Write uploaded files into the Hopsworks tables.

upload.py runs this inside Hopsworks, because the tables can't be reached from outside. It lies
there in one folder with housing_core and a <table>.parquet file per table.
"""

import os
from pathlib import Path

import pandas as pd
from housing_core import store


def restore_types(table: store.Table, rows: pd.DataFrame) -> pd.DataFrame:
    """Hopsworks returns UTC times without their time zone."""
    rows = rows[list(table.schema)].copy()
    for name, dtype in table.schema.items():
        if dtype.endswith("UTC]"):
            rows[name] = pd.to_datetime(rows[name], utc=True)
    return rows.astype(table.schema)


def check_unique(table: store.Table, rows: pd.DataFrame) -> None:
    if rows.duplicated([*table.key, "collected_at"]).any():
        raise ValueError(f"{table.name} contains rows more than once")


def check(table: store.Table, uploaded: pd.DataFrame, stored: pd.DataFrame) -> None:
    """Fail unless every uploaded row is stored exactly once, with the same values."""
    check_unique(table, stored)
    key = [*table.key, "collected_at"]
    found = uploaded[key].merge(stored, on=key)[list(uploaded)]
    if len(found) != len(uploaded):
        raise ValueError(f"{table.name} has {len(found)} of the {len(uploaded)} uploaded rows")
    pd.testing.assert_frame_equal(found, uploaded.reset_index(drop=True))


def main() -> None:
    project = store.connect()
    for table in (store.VACANCIES, store.AVERAGES, store.RULES):
        path = Path(__file__).with_name(f"{table.name}.parquet")
        if not path.exists():
            continue
        uploaded = pd.read_parquet(path).astype(table.schema)
        check_unique(table, uploaded)  # once stored, repeated rows would block every later load
        store.write(project, table, uploaded)

        group = project.get_feature_store(store.FEATURE_STORE).get_feature_group(
            table.name, version=table.version
        )
        stored = restore_types(table, group.read())
        check(table, uploaded, stored)

        copy = Path("/hopsfs") / table.copy_path
        copy.parent.mkdir(parents=True, exist_ok=True)
        unfinished = copy.with_suffix(".tmp")
        stored.to_parquet(unfinished, index=False)
        os.replace(unfinished, copy)
        print(f"{table.name}: uploaded {len(uploaded)} rows, {len(stored)} stored in total")


if __name__ == "__main__":
    main()
