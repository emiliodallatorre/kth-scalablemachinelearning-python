"""Upload collected files to Hopsworks. Uploading the same file twice is harmless.

The tables can only be written inside Hopsworks, so this uploads the files and then runs
write_tables.py there.
"""

import argparse
import shutil
import tempfile
from pathlib import Path

import housing_core
import pandas as pd
from hopsworks.project import Project
from housing_core import store

from housing_pipelines import write_tables

FOLDER = "Resources/housing/upload"
JOB = "housing-write-tables"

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
        (tables[name], pd.concat(parts).drop_duplicates(ignore_index=True))
        for name, parts in files.items()
    ]


def prepare(folder: Path, batches: list[tuple[store.Table, pd.DataFrame]]) -> None:
    """Put everything that write_tables.py needs into one folder."""
    shutil.copy(write_tables.__file__, folder)
    shutil.copytree(
        Path(housing_core.__file__).parent,
        folder / "housing_core",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    for table, rows in batches:
        rows[list(table.schema)].astype(table.schema).to_parquet(
            folder / f"{table.name}.parquet", index=False
        )


def run_job(project: Project) -> None:
    """Run the uploaded write_tables.py and show what it printed."""
    script = project.get_dataset_api().get(f"{FOLDER}/write_tables.py")
    jobs = project.get_job_api()
    config = jobs.get_configuration("PYTHON")
    # The server's own path: the client would build a wrong one from the project name.
    config["appPath"] = "hdfs://" + script["attributes"]["path"]
    config["environmentName"] = "python-feature-pipeline"
    config["resourceConfig"].update(cores=1, memory=4096)
    execution = jobs.create_job(JOB, config).run(await_termination=False)
    try:
        execution.await_termination()  # raises if the job failed
    finally:
        with tempfile.TemporaryDirectory() as folder:
            for log in execution.download_logs(folder):
                if log:
                    print(Path(log).read_text())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="folder with .parquet files, searched fully")
    args = parser.parse_args()
    paths = sorted(args.folder.rglob("*.parquet"))
    if not paths:
        parser.error(f"no .parquet files in {args.folder}")
    batches = group_by_table(paths)
    project = store.connect()
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary) / Path(FOLDER).name
        folder.mkdir()
        prepare(folder, batches)
        files = project.get_dataset_api()
        if not files.exists(str(Path(FOLDER).parent)):
            files.mkdir(str(Path(FOLDER).parent))
        files.upload(str(folder), str(Path(FOLDER).parent), overwrite=True)
    run_job(project)


if __name__ == "__main__":
    main()
