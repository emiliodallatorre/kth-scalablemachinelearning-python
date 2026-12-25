"""Write uploaded files into the Hopsworks tables.

upload.py runs this inside Hopsworks, because the tables can't be reached from outside. It lies
there in one folder with housing_core and a <table>.parquet file per table.
"""

import os
from pathlib import Path

import pandas as pd
from housing_core import store


def check(table: store.Table, uploaded: pd.DataFrame, stored: pd.DataFrame) -> None:
    """Fail unless every uploaded row is stored exactly once."""
    key = [*table.key, "collected_at"]
    if stored.duplicated(key).any():
        raise ValueError(f"{table.name} contains rows more than once")
    found = uploaded[key].merge(stored[key], on=key)
    if len(found) != len(uploaded):
        raise ValueError(f"{table.name} has {len(found)} of the {len(uploaded)} uploaded rows")


def main() -> None:
    project = store.connect()
    for table in (store.VACANCIES, store.AVERAGES, store.RULES):
        path = Path(__file__).with_name(f"{table.name}.parquet")
        if not path.exists():
            continue
        uploaded = pd.read_parquet(path).astype(table.schema)
        store.write(project, table, uploaded)

        group = project.get_feature_store(store.FEATURE_STORE).get_feature_group(
            table.name, version=table.version
        )
        stored = group.read()[list(table.schema)].astype(table.schema)
        check(table, uploaded, stored)

        copy = Path("/hopsfs") / table.copy_path
        copy.parent.mkdir(parents=True, exist_ok=True)
        unfinished = copy.with_suffix(".tmp")
        stored.to_parquet(unfinished, index=False)
        os.replace(unfinished, copy)
        print(f"{table.name}: uploaded {len(uploaded)} rows, {len(stored)} stored in total")


if __name__ == "__main__":
    main()
