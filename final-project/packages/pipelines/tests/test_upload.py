from pathlib import Path

import pandas as pd
import pytest
from housing_core import store
from housing_pipelines.upload import group_by_table


def empty(table: store.Table) -> pd.DataFrame:
    return pd.DataFrame({name: pd.Series(dtype=dtype) for name, dtype in table.schema.items()})


def test_files_of_the_same_table_are_combined(tmp_path):
    for name in ("sssb-vacancies-1", "sssb-vacancies-2", "sssb-stats"):
        rows = empty(store.VACANCIES)
        rows.loc[0, "object_number"] = name
        rows.astype(store.VACANCIES.schema).to_parquet(tmp_path / f"{name}.parquet")
    empty(store.RULES).to_parquet(tmp_path / "sssb-rules-1.parquet")
    batches = group_by_table(sorted(tmp_path.glob("*.parquet")))
    assert {table.name: len(rows) for table, rows in batches} == {
        "vacancy_snapshots": 3,
        "rule_passages": 0,
    }


def test_unknown_files_are_an_error():
    with pytest.raises(ValueError, match="No table for other.parquet"):
        group_by_table([Path("other.parquet")])


@pytest.mark.parametrize("table", [store.VACANCIES, store.AVERAGES, store.RULES])
def test_keys_are_in_the_schema(table):
    assert {*table.key, "collected_at"} <= table.schema.keys()
