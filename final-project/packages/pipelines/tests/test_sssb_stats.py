import json

import pandas as pd
from housing_core.schemas import VACANCY_SNAPSHOTS
from housing_pipelines.collectors.sssb_stats import convert

# Made-up values in the format of the real files.
LISTING = {
    "key": "1-2-3__2026-08-27",
    "objektNr": "1-2-3",
    "publiceratDatum": "2026-08-27",
    "deadline": "2026-08-31T16:00",
    "adress": "Gatan 1 / 1001",
    "omrade": "Jerum",
    "typ": "1 rum & pentry",
    "yta": 39,
    "vaning": "Bottenvåning",
    "hiss": "Ja",
    "hyra": "8\xa0834",
    "inflyttningDatum": "2026-10-01",
    "detaljUrl": "http://minasidor.sssb.se/x",
}


def test_convert(tmp_path):
    (tmp_path / "data/listings").mkdir(parents=True)
    (tmp_path / "data/snapshots").mkdir()
    (tmp_path / "data/listings/a.json").write_text(json.dumps(LISTING), encoding="utf-8")
    (tmp_path / "data/snapshots/2026-08.csv").write_text(
        "ts,listing_key,kodagar,antal_sokande\n"
        "2026-08-27T17:00:00+02:00,1-2-3__2026-08-27,0,0\n"
        "2026-08-31T15:59:00+02:00,1-2-3__2026-08-27,864,12\n"
    )
    table = convert(tmp_path)
    assert table.dtypes.astype(str).to_dict() == VACANCY_SNAPSHOTS
    first, last = table.iloc[0], table.iloc[1]
    assert pd.isna(first.leading_queue_days)
    assert (last.leading_queue_days, last.applicants, last.monthly_rent_sek) == (864, 12, 8834)
    assert last.closes_at - last.collected_at == pd.Timedelta(minutes=1)
