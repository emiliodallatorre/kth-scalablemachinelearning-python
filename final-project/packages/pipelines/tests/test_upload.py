import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
from housing_core import store
from housing_pipelines.upload import group_by_table, prepare
from housing_pipelines.write_tables import check, restore_types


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


def test_the_same_file_twice_counts_once(tmp_path):
    for folder in ("a", "b"):
        (tmp_path / folder).mkdir()
        averages("Lappis").to_parquet(tmp_path / folder / "sssb-area-averages-1.parquet")
    [(_, rows)] = group_by_table(sorted(tmp_path.rglob("*.parquet")))
    assert len(rows) == 1


def test_unknown_files_are_an_error():
    with pytest.raises(ValueError, match="No table for other.parquet"):
        group_by_table([Path("other.parquet")])


@pytest.mark.parametrize("table", [store.VACANCIES, store.AVERAGES, store.RULES])
def test_keys_are_in_the_schema(table):
    assert {*table.key, "collected_at"} <= table.schema.keys()


def test_uploaded_folder_works_on_its_own(tmp_path):
    prepare(tmp_path, [(store.RULES, empty(store.RULES))])
    assert (tmp_path / "rule_passages.parquet").exists()
    code = "import write_tables; print(write_tables.store.__file__)"
    run = subprocess.run(
        [sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True, check=True
    )
    assert run.stdout.strip() == str(tmp_path / "housing_core" / "store.py")


def averages(*areas: str) -> pd.DataFrame:
    time = pd.Timestamp("2026-12-25", tz="UTC")
    rows = pd.DataFrame({"area": areas, "housing_type": "Rum i korridor", "collected_at": time})
    return rows.reindex(columns=list(store.AVERAGES.schema)).astype(store.AVERAGES.schema)


def test_check_accepts_stored_rows():
    check(store.AVERAGES, averages("Lappis"), averages("Lappis", "Kungshamra"))


@pytest.mark.parametrize("stored", [("Kungshamra",), ("Lappis", "Lappis")])
def test_check_finds_missing_and_repeated_rows(stored):
    with pytest.raises(ValueError):
        check(store.AVERAGES, averages("Lappis"), averages(*stored))


def test_check_finds_changed_values():
    stored = averages("Lappis")
    stored["url"] = "https://example.com"
    with pytest.raises(AssertionError):
        check(store.AVERAGES, averages("Lappis"), stored)


def test_times_without_time_zone_are_utc():
    rows = averages("Lappis")
    returned = rows.assign(collected_at=rows["collected_at"].dt.tz_localize(None))
    pd.testing.assert_frame_equal(restore_types(store.AVERAGES, returned), rows)
