import json
from datetime import UTC, datetime, timedelta

import httpx
import pandas as pd
import pytest
from housing_core.schemas import VACANCY_SNAPSHOTS
from housing_pipelines.collectors import sssb_vacancies as sssb

# Trimmed from a real response of 22 December 2026.
LISTING = {
    "objektNr": "2118-0405-003",
    "adress": "Körsbärsvägen 4 B / 1201",
    "omrade": "Forum",
    "hyra": "4\xa0824",
    "typ": "Rum i korridor",
    "yta": 18,
    "vaning": "2",
    "inflyttningDatum": "270116",
    "detaljUrl": "http://minasidor.sssb.se/lediga-bostader/lagenhet/?refid=abc",
    "hiss": "Ja",
    "antalIntresse": "207 (5st)",
    "egenskaper": [{"beskrivning": "10 mån hyra"}, {"beskrivning": "Elström ingår"}],
    "publiceratDatum": "2026-12-21",
}
BOOKING = '<div class="IntresseMeddelande">Kan bokas till {:%Y-%m-%d klockan %H:%M}. Erbjudande</div>'
CLOSES_AT = datetime(2027, 1, 4, 15, 0, tzinfo=UTC)


def client(listings, closes_at=CLOSES_AT, total=None, list_failures=0):
    """Fake SSSB; the first `list_failures` requests for the list return an error page."""
    failures = iter([True] * list_failures)

    def respond(request):
        if "refid" in request.url.params:
            text = BOOKING.format(closes_at.astimezone(sssb.STOCKHOLM))
            answer = {"html": {sssb.BOOKING_WIDGET: text}}
        elif next(failures, False):
            return httpx.Response(200, text="<html>Störningar</html>")
        else:
            count = len(listings) if total is None else total
            answer = {"data": {sssb.LIST_WIDGET: listings, sssb.PAGING_WIDGET: {"alla": str(count)}}}
        return httpx.Response(200, text=f"c({json.dumps(answer)});")

    return httpx.Client(transport=httpx.MockTransport(respond))


@pytest.fixture
def sleeps(monkeypatch):
    calls = []
    monkeypatch.setattr(sssb.time, "sleep", calls.append)
    return calls


def test_snapshot_table(tmp_path):
    sssb.take_snapshot(client([LISTING]), tmp_path, {})
    table = pd.read_parquet(next(tmp_path.glob("*.parquet")))
    assert table.dtypes.astype(str).to_dict() == VACANCY_SNAPSHOTS
    row = table.iloc[0]
    assert (row.leading_queue_days, row.applicants, row.monthly_rent_sek) == (207, 5, 4824)
    assert row.closes_at == CLOSES_AT  # 16:00 in Stockholm
    assert row.move_in_on == datetime(2027, 1, 16)
    assert row.properties == "10 mån hyra; Elström ingår"


@pytest.mark.parametrize(("interest", "days", "applicants"), [("0 (0st)", None, 0), ("0 (1st)", 0, 1)])
def test_no_applicants_is_not_zero_queue_days(interest, days, applicants):
    row = sssb.parse_listing(LISTING | {"antalIntresse": interest}, CLOSES_AT, None)
    assert (row["leading_queue_days"], row["applicants"]) == (days, applicants)


def test_no_open_vacancies_gives_an_empty_table(tmp_path):
    sssb.take_snapshot(client([]), tmp_path, {})
    table = pd.read_parquet(next(tmp_path.glob("*.parquet")))
    assert table.empty
    assert table.dtypes.astype(str).to_dict() == VACANCY_SNAPSHOTS


def test_incomplete_list_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="reports 84"):
        sssb.take_snapshot(client([LISTING], total=84), tmp_path, {})


def test_raw_data_is_kept_when_parsing_fails(tmp_path):
    with pytest.raises(ValueError, match="queue format"):
        sssb.take_snapshot(client([LISTING | {"antalIntresse": "?"}]), tmp_path, {})
    assert len(list(tmp_path.glob("*.json.gz"))) == 1


def test_retries_when_the_site_fails(tmp_path, sleeps):
    sssb.take_snapshot(client([LISTING], list_failures=9), tmp_path, {})
    assert len(sleeps) == 9
    with pytest.raises(json.JSONDecodeError):
        sssb.take_snapshot(client([LISTING], list_failures=10), tmp_path, {})


@pytest.mark.parametrize(("closes_in", "waits"), [(30, True), (90, False), (-5, False)])
def test_waits_only_for_a_closing_within_the_limit(tmp_path, sleeps, monkeypatch, closes_in, waits):
    snapshots = []
    take_snapshot = sssb.take_snapshot
    monkeypatch.setattr(sssb, "take_snapshot", lambda *a: (snapshots.append(1), take_snapshot(*a)))
    closes_at = datetime.now(UTC) + timedelta(minutes=closes_in)
    sssb.collect(client([LISTING], closes_at), tmp_path, timedelta(minutes=60))
    assert len(snapshots) == (2 if waits else 1)
    if waits:
        # One minute before closing; the page shows whole minutes.
        assert 28 * 60 - 5 <= sleeps[0] <= 29 * 60


def test_final_snapshot_is_taken_when_the_first_one_fails(tmp_path, sleeps):
    closes_at = datetime.now(UTC) + timedelta(minutes=30)
    broken = LISTING | {"antalIntresse": "?"}
    with pytest.raises(ValueError, match="queue format"):
        sssb.collect(client([broken], closes_at), tmp_path, timedelta(minutes=60))
    assert len(sleeps) == 1


def test_waits_for_the_usual_closing_when_none_is_known(tmp_path, sleeps, monkeypatch):
    class Afternoon(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2027, 1, 4, 14, 7, tzinfo=UTC)  # 15:07 in Stockholm

    monkeypatch.setattr(sssb, "datetime", Afternoon)
    monkeypatch.setattr(sssb, "fetch_closing_time", lambda *_: None)
    sssb.collect(client([LISTING]), tmp_path, timedelta(minutes=60))
    assert sleeps == [52 * 60]
