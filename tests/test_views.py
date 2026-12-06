"""List and CSV views, date display, and saved preferences."""

import os

import pytest

from conftest import utc


@pytest.fixture
def movies(fake):
    fake.movie("Zodiac", utc("2026-12-04 20:00"), 2007)
    fake.movie("Alien", utc("2026-11-20 20:00"), 1979)
    fake.movie("Untitled", utc("2026-10-01 20:00"))  # no year


def test_list_view_shows_title_year_and_date(open_app, movies):
    app = open_app()
    assert app.list_rows() == [
        ("Zodiac", "2007", "Dec 4, 2026"),
        ("Alien", "1979", "Nov 20, 2026"),
        ("Untitled", "", "Oct 1, 2026"),
    ]
    assert app.list_numbers() == [3, 2, 1]


def test_csv_view_shows_title_year_and_date_completed(open_app, movies):
    app = open_app().click("#view-table")
    assert app.csv_header() == ["#", "Title (Year)", "Date Completed ▼"]
    assert app.csv_rows() == [
        ("3", "Zodiac (2007)", "Dec 4, 2026"),
        ("2", "Alien (1979)", "Nov 20, 2026"),
        ("1", "Untitled", "Oct 1, 2026"),
    ]


def test_switching_views_does_not_refetch(open_app, fake, movies):
    app = open_app()
    app.click("#view-table").click("#view-list").click("#view-table")
    assert len(fake.item_requests("Movie")) == 1


def test_shows_list_shows_latest_episode(open_app, fake):
    fake.episode("Severance", utc("2026-12-03 20:00"), 2, 3, "Who Is Alive?")
    fake.episode("Severance", utc("2026-12-01 20:00"), 2, 2, "Goodbye")
    fake.episode("Andor", utc("2026-11-01 20:00"), 1, 1, "Kassa")
    app = open_app().click("#tab-shows")
    assert app.list_rows() == [
        ("Severance", "S02E03 · Who Is Alive?", "Dec 3, 2026"),
        ("Andor", "S01E01 · Kassa", "Nov 1, 2026"),
    ]


def test_shows_csv_uses_series_premiere_year(open_app, fake):
    fake.episode("Severance", utc("2026-12-03 20:00"))
    fake.episode("Andor", utc("2026-11-01 20:00"))
    fake.series_years = {"s-Severance": 2022, "s-Andor": 2022}
    app = open_app().click("#tab-shows").click("#view-table")
    assert app.csv_rows() == [("2", "Severance (2022)", "Dec 3, 2026"), ("1", "Andor (2022)", "Nov 1, 2026")]


def test_shows_still_listed_when_year_lookup_fails(open_app, fake):
    fake.episode("Severance", utc("2026-12-03 20:00"))
    fake.fail = lambda path, q: 500 if "ids" in q else None
    app = open_app().click("#tab-shows").click("#view-table")
    assert app.csv_rows() == [("1", "Severance", "Dec 3, 2026")]


def test_empty_history(open_app):
    app = open_app()
    assert app.message() == "Nothing watched in 2026."
    assert app.status() == "0 movies in 2026"
    assert app.year("all").message() == "Nothing played yet for this user."
    assert app.status() == "0 movies"


@pytest.mark.parametrize("timezone_id, locale, expected", [
    ("UTC", "en-US", "Dec 5, 2026"),
    ("America/New_York", "en-US", "Dec 4, 2026"),   # 03:00 UTC is still Dec 4 there
    ("Asia/Tokyo", "de-DE", "Dec 5, 2026"),         # format is fixed regardless of locale
])
def test_dates_use_viewers_time_zone_and_fixed_format(open_app, fake, timezone_id, locale, expected):
    fake.movie("Late Night", utc("2026-12-05 03:00"))
    app = open_app(timezone_id=timezone_id, locale=locale)
    assert app.text(".row .when") == expected
    assert app.click("#view-table").csv_rows()[0][2] == expected


def test_view_and_sort_are_remembered(open_app, movies):
    app = open_app()
    app.click("#view-table").select("#sort", "name")
    app.click("#dir")
    app.reload()
    assert app.page.get_attribute("#view-table", "aria-selected") == "true"
    assert app.page.input_value("#sort") == "name"
    assert app.text("#dir") == "Z → A"
    assert app.csv_titles() == ["Zodiac", "Untitled", "Alien"]


def test_invalid_saved_preferences_fall_back_to_defaults(open_app, movies):
    app = open_app(prefs={"view": "x", "sort": "bogus", "dir": 7})
    assert app.page.get_attribute("#view-list", "aria-selected") == "true"
    assert app.page.input_value("#sort") == "date"
    assert app.text("#dir") == "Newest first"
    assert app.list_names()[0] == "Zodiac"


def test_footer_shows_version(open_app):
    app = open_app()
    expected = os.environ.get("EXPECT_VERSION", "dev")   # set when testing a stamped release copy
    assert app.text("footer #version") == expected
    assert app.page.get_attribute("footer a", "href") == "https://github.com/fuzzylimes/lastwatched-jf/releases"
