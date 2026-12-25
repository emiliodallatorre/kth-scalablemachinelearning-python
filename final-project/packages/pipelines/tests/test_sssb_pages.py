import httpx
import pandas as pd
import pytest
from bs4 import BeautifulSoup
from housing_core.features import unit_type
from housing_core.schemas import AREA_AVERAGES, RULE_PASSAGES
from housing_pipelines.collectors import download, sssb_pages

AREA = """
<body><h1>Hugin &amp; Munin</h1><table class="facts-table">
<tr class="fact-row"><td class="number">8</td><td class="desc">Room in collective apartment</td>
  <td class="queue">115  days</td></tr>
<tr class="fact-row"><td class="number">1</td><td class="desc">2 rooms &amp; kitchen</td>
  <td class="queue">- days</td></tr>
<tr class="fact-row"><td class="number">Measured during the period 2026-01-01 to 2026-12-31</td>
  <td class="desc"></td><td class="queue"></td></tr>
</table></body>"""
RULES = """
<body><header>Menu</header><div>Start / Queue rules</div><h1>Queue&nbsp;rules</h1><p>Intro with <a>a link</a>.</p>
<h2>Your queue</h2><ul><li>One <strong>account</strong></li><li><p>Not transferable</p></li></ul>
<h4>How long?</h4><p>36 months.</p><h2>Blocked</h2><p>For six months.</p>
<p>Read more about offers &rarr;</p><footer>Contact</footer></body>"""


def test_area_averages():
    rows = sssb_pages.parse_averages(BeautifulSoup(AREA, "html.parser"))
    assert [(r["area"], r["unit_type"], r["average_queue_days"]) for r in rows] == [
        ("Hugin", "collective room", 115),
        ("Munin", "collective room", 115),
        ("Hugin", "2 room", None),
        ("Munin", "2 room", None),
    ]


def test_rules_are_split_by_heading_without_navigation():
    passages = sssb_pages.parse_passages(BeautifulSoup(RULES, "html.parser"))
    assert {p["title"] for p in passages} == {"Queue rules"}
    assert {p["heading"]: p["text"] for p in passages} == {
        "": "Intro with a link.",
        "Your queue": "- One account\n- Not transferable",
        "Your queue > How long?": "36 months.",
        "Blocked": "For six months.",
    }


@pytest.mark.parametrize(
    ("swedish", "english"),
    [
        ("Rum i korridor", "Corridor rooms"),
        ("Rum i kollektiv", "Room in collective apartment"),
        ("1 rum i dubblettlägenhet", "Room in a double"),
        ("1 rum & pentry", "1 room & kitchen/kitchenette"),
        ("3 rum & kök", "3 rooms & kitchenette"),
    ],
)
def test_unit_type_matches_vacancies_with_averages(swedish, english):
    assert unit_type(swedish) == unit_type(english)


def test_collect_retries_an_empty_answer(tmp_path, monkeypatch):
    monkeypatch.setattr(download.time, "sleep", lambda _: None)
    monkeypatch.setattr(sssb_pages, "RULE_PAGES", ["rules"])
    pages = [
        {"slug": "hugin", "link": "https://sssb/hugin", "template": sssb_pages.AREA_TEMPLATE},
        {"slug": "rules", "link": "https://sssb/rules", "template": ""},
    ]
    pages = [page | {"modified_gmt": "2026-10-12T14:12:18"} for page in pages]
    empty_first = {"/hugin", "/wp-json"}

    def respond(request):
        if request.url.path in empty_first:
            empty_first.remove(request.url.path)
            return httpx.Response(200, text="")
        if "page" in request.url.params:  # one page per request, to check that all are read
            page = pages[int(request.url.params["page"]) - 1]
            return httpx.Response(200, json=[page], headers={"X-WP-TotalPages": "2"})
        return httpx.Response(200, text=AREA if request.url.path == "/hugin" else RULES)

    sssb_pages.collect(httpx.Client(transport=httpx.MockTransport(respond)), tmp_path)
    averages = pd.read_parquet(next(tmp_path.glob("sssb-area-averages-*.parquet")))
    rules = pd.read_parquet(next(tmp_path.glob("sssb-rules-*.parquet")))
    assert averages.dtypes.astype(str).to_dict() == AREA_AVERAGES
    assert rules.dtypes.astype(str).to_dict() == RULE_PASSAGES
    assert (len(averages), rules.url[0]) == (4, "https://sssb/rules")
