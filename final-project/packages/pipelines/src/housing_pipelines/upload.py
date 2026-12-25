"""Upload collected files to Hopsworks. Uploading the same file twice is harmless."""

import argparse
from pathlib import Path

import pandas as pd
from housing_core import store

TABLES = {
    "sssb-vacancies-": store.VACANCIES,
    "sssb-stats": store.VACANCIES,
    "sssb-area-averages-": store.AVERAGES,
    "sssb-rules-": store.RULES,
}


def group_by_table(paths: list[Path]) -> list[tuple[store.Table, pd.DataFrame]]:
    """Combine all files of the same table, so that each table is written once."""
    files: dict[str, list[pd.DataFrame]] = {}
    tables = {table.name: table for table in TABLES.values()}
    for path in paths:
        prefix = next((prefix for prefix in TABLES if path.name.startswith(prefix)), None)
        if prefix is None:
            raise ValueError(f"No table for {path.name}")
        files.setdefault(TABLES[prefix].name, []).append(pd.read_parquet(path))
    return [
        (tables[name], pd.concat(parts, ignore_index=True)) for name, parts in files.items()
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="folder with .parquet files, searched fully")
    args = parser.parse_args()
    paths = sorted(args.folder.rglob("*.parquet"))
    if not paths:
        parser.error(f"no .parquet files in {args.folder}")
    batches = group_by_table(paths)
    project = store.connect()
    for table, rows in batches:
        store.write(project, table, rows)
        print(f"Uploaded {len(rows)} rows to {table.name}")


if __name__ == "__main__":
    main()
