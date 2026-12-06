"""Sorting by watch date and name, in both views."""

import pytest

from conftest import utc


@pytest.fixture
def movies(fake):
    fake.movie("Zodiac", utc("2026-12-04 20:00"), 2007)
    fake.movie("alien", utc("2026-11-20 20:00"), 1979)
    fake.movie("Part 10", utc("2026-10-01 20:00"))
    fake.movie("Part 2", utc("2026-09-15 20:00"))


NEWEST = ["Zodiac", "alien", "Part 10", "Part 2"]
A_TO_Z = ["alien", "Part 2", "Part 10", "Zodiac"]   # case-insensitive, numbers in order


def test_default_is_newest_first(open_app, movies):
    app = open_app()
    assert app.list_names() == NEWEST
    assert app.text("#dir") == "Newest first"


def test_reverse_button_toggles_date_order(open_app, movies):
    app = open_app().click("#dir")
    assert app.list_names() == NEWEST[::-1]
    assert app.text("#dir") == "Oldest first"
    assert app.click("#dir").list_names() == NEWEST


def test_name_sort_starts_a_to_z_and_reverses(open_app, movies):
    app = open_app().select("#sort", "name")
    assert app.list_names() == A_TO_Z
    assert app.text("#dir") == "A → Z"
    assert app.click("#dir").list_names() == A_TO_Z[::-1]
    assert app.text("#dir") == "Z → A"


def test_switching_back_to_date_starts_newest_first(open_app, movies):
    app = open_app().click("#dir").select("#sort", "name").select("#sort", "date")
    assert app.list_names() == NEWEST


def test_csv_follows_the_same_sort(open_app, movies):
    app = open_app().select("#sort", "name").click("#view-table")
    assert app.csv_titles() == A_TO_Z


def test_csv_header_click_sorts_and_second_click_reverses(open_app, movies):
    app = open_app().click("#view-table")
    app.click("th button[data-sort=name]")
    assert app.csv_titles() == A_TO_Z
    assert app.csv_header() == ["#", "Title (Year) ▲", "Date Completed"]
    assert (app.page.input_value("#sort"), app.text("#dir")) == ("name", "A → Z")
    app.click("th button[data-sort=name]")
    assert app.csv_titles() == A_TO_Z[::-1]
    app.click("th button[data-sort=date]")
    assert app.csv_titles() == NEWEST
    app.click("th button[data-sort=date]")
    assert app.csv_titles() == NEWEST[::-1]


def test_sorting_does_not_refetch(open_app, fake, movies):
    app = open_app()
    app.click("#dir").select("#sort", "name").click("#view-table").click("th button[data-sort=date]")
    assert len(fake.item_requests("Movie")) == 1


@pytest.fixture
def same_day(fake):
    # All on Dec 5 in New York (UTC-5). Names are chosen so that name order
    # differs from watch order, and two are one second apart.
    fake.movie("Alpha", utc("2026-12-06 03:30"))      # 10:30 PM Dec 5 local (Dec 6 in UTC)
    fake.movie("Delta", "2026-12-05T23:15:00.0000000Z")
    fake.movie("Bravo", "2026-12-05T23:14:59.0000000Z")
    fake.movie("Charlie", utc("2026-12-05 14:00"))
    fake.movie("Echo", utc("2026-12-04 22:00"))       # Dec 4 local


SAME_DAY_NEWEST = ["Alpha", "Delta", "Bravo", "Charlie", "Echo"]


def test_same_day_items_keep_full_timestamp_order(open_app, same_day):
    app = open_app(timezone_id="America/New_York")
    assert [r[2] for r in app.list_rows()] == ["Dec 5, 2026"] * 4 + ["Dec 4, 2026"]
    assert app.list_names() == SAME_DAY_NEWEST
    assert app.click("#dir").list_names() == SAME_DAY_NEWEST[::-1]
    assert app.click("#view-table").csv_titles() == SAME_DAY_NEWEST[::-1]
    assert app.click("#dir").csv_titles() == SAME_DAY_NEWEST


def test_same_day_shows_ordered_by_latest_episode_time(open_app, fake):
    fake.episode("Zeta", utc("2026-12-05 22:00"))
    fake.episode("Atlas", utc("2026-12-05 20:00"))
    fake.episode("Zeta", utc("2026-12-05 15:00"))
    fake.episode("Mira", utc("2026-12-05 16:00"))
    app = open_app().click("#tab-shows")
    assert app.list_names() == ["Zeta", "Atlas", "Mira"]
    assert app.click("#dir").list_names() == ["Mira", "Atlas", "Zeta"]


def test_identical_names_fall_back_to_date_order(open_app, fake):
    fake.movie("Dune", utc("2021-10-22 20:00"), 2021)
    fake.movie("Dune", utc("2024-03-01 20:00"), 1984)
    app = open_app().year("all").select("#sort", "name").click("#view-table")
    assert [r[1] for r in app.csv_rows()] == ["Dune (2021)", "Dune (1984)"]
