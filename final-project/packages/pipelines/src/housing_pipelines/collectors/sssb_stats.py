"""Convert the history recorded by https://github.com/Svadola/sssb-stats to our snapshot table.

It reads a local clone of that repository, which has recorded SSSB since 10 June 2026.
The author gave us permission to use the data; credit them wherever it is used.
"""

import argparse
import json
from pathlib import Path

import pandas as pd
from housing_core.schemas import VACANCY_SNAPSHOTS


def convert(clone: Path) -> pd.DataFrame:
    listings = pd.DataFrame(
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((clone / "data/listings").glob("*.json"))
    )
    snapshots = pd.concat(
        pd.read_csv(path) for path in sorted((clone / "data/snapshots").glob("*.csv"))
    )
    merged = snapshots.merge(
        listings, left_on="listing_key", right_on="key", how="left", validate="many_to_one"
    )
    if merged["key"].isna().any():
        raise ValueError("Some snapshots have no matching vacancy")

    closes_at = pd.to_datetime(merged["deadline"]).dt.tz_localize("Europe/Stockholm")
    applicants = merged["antal_sokande"]
    table = pd.DataFrame(
        {
            "source": "sssb-stats",
            "collected_at": pd.to_datetime(merged["ts"], utc=True),
            "object_number": merged["objektNr"],
            "published_on": pd.to_datetime(merged["publiceratDatum"]),
            "closes_at": closes_at.dt.tz_convert("UTC"),
            "address": merged["adress"],
            # SSSB renamed this area in autumn 2026.
            "area": merged["omrade"].replace("Skärmarbrink", "Hammarbyhemmet"),
            "housing_type": merged["typ"],
            "size_m2": merged["yta"],
            "floor": merged["vaning"],
            "has_elevator": merged["hiss"].map({"Ja": True, "Nej": False}),
            "monthly_rent_sek": pd.to_numeric(merged["hyra"].str.replace(r"\s", "", regex=True)),
            "properties": None,  # not recorded
            "move_in_on": pd.to_datetime(merged["inflyttningDatum"]),
            "applicants": applicants,
            "leading_queue_days": merged["kodagar"].where(applicants > 0),
            "url": merged["detaljUrl"].str.replace("http://", "https://"),
        }
    )
    return table[list(VACANCY_SNAPSHOTS)].astype(VACANCY_SNAPSHOTS)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clone", type=Path, help="folder with a clone of Svadola/sssb-stats")
    parser.add_argument("--output", type=Path, default=Path("data/sssb-stats.parquet"))
    args = parser.parse_args()
    table = convert(args.clone)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    table.to_parquet(args.output, index=False)
    print(f"Saved {len(table)} snapshots to {args.output}")


if __name__ == "__main__":
    main()
