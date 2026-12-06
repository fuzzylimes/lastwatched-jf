"""The year filter and numbering by watch order."""

import pytest

from conftest import utc


@pytest.fixture
def movies(fake):
    fake.movie("Charlie", utc("2026-06-01 20:00"))
    fake.movie("Alpha", utc("2026-01-10 20:00"))
    fake.movie("Bravo", utc("2026-03-05 20:00"))
    fake.movie("Old Two", utc("2025-08-01 20:00"))
    fake.movie("Old One", utc("2025-02-01 20:00"))
    fake.movie("Ancient", utc("2022-05-01 20:00"))


def test_defaults_to_current_year(open_app, movies):
    app = open_app()
    assert app.page.input_value("#year") == "2026"
    assert app.list_names() == ["Charlie", "Bravo", "Alpha"]
    assert app.status() == "3 movies in 2026"


def test_year_list_has_years_with_watches(open_app, movies):
    app = open_app()
    assert app.years() == ["All years", "2026", "2025", "2022"]


def test_current_year_is_listed_even_with_no_watches(open_app, fake):
    fake.movie("Old One", utc("2025-02-01 20:00"))
    app = open_app()
    assert app.years() == ["All years", "2026", "2025"]
    assert app.message() == "Nothing watched in 2026."
    assert app.year(2025).list_names() == ["Old One"]
    assert app.status() == "1 movie in 2025"
    assert app.years() == ["All years", "2026", "2025"]   # still offered after choosing another year


def test_choosing_a_year_filters_without_refetching(open_app, fake, movies):
    app = open_app().year(2025)
    assert app.list_names() == ["Old Two", "Old One"]
    assert app.year("all").list_names() == ["Charlie", "Bravo", "Alpha", "Old Two", "Old One", "Ancient"]
    assert app.status() == "6 movies"
    assert len(fake.item_requests("Movie")) == 1


def test_numbers_follow_watch_order_whatever_the_sort(open_app, movies):
    app = open_app()
    assert list(zip(app.list_numbers(), app.list_names())) == [(3, "Charlie"), (2, "Bravo"), (1, "Alpha")]
    app.click("#dir")
    assert list(zip(app.list_numbers(), app.list_names())) == [(1, "Alpha"), (2, "Bravo"), (3, "Charlie")]
    app.select("#sort", "name")
    assert list(zip(app.list_numbers(), app.list_names())) == [(1, "Alpha"), (2, "Bravo"), (3, "Charlie")]
    app.click("#dir")
    assert list(zip(app.list_numbers(), app.list_names())) == [(3, "Charlie"), (2, "Bravo"), (1, "Alpha")]


def test_numbers_restart_for_each_year(open_app, movies):
    app = open_app().year(2025)
    assert list(zip(app.list_numbers(), app.list_names())) == [(2, "Old Two"), (1, "Old One")]


def test_all_years_numbers_across_whole_history(open_app, movies):
    app = open_app().year("all")
    assert app.list_numbers() == [6, 5, 4, 3, 2, 1]
    assert app.list_names()[-1] == "Ancient"


def test_csv_has_number_column(open_app, movies):
    app = open_app().click("#view-table").select("#sort", "name")
    assert app.csv_rows() == [
        ("1", "Alpha", "Jan 10, 2026"),
        ("2", "Bravo", "Mar 5, 2026"),
        ("3", "Charlie", "Jun 1, 2026"),
    ]


def test_year_follows_viewers_time_zone(open_app, fake):
    # 03:00 UTC on Jan 1 2026 is still Dec 31 2025 in New York.
    fake.movie("New Year's Eve", utc("2026-01-01 03:00"))
    ny = open_app(timezone_id="America/New_York")
    assert ny.message() == "Nothing watched in 2026."
    assert ny.year(2025).list_rows() == [("New Year's Eve", "", "Dec 31, 2025")]
    utc_app = open_app(timezone_id="UTC")
    assert utc_app.list_names() == ["New Year's Eve"]


def test_year_is_kept_across_tabs_and_users_but_not_reloads(open_app, fake, movies):
    fake.episode("Andor", utc("2025-03-01 20:00"))
    app = open_app().year(2025)
    app.click("#tab-shows")
    assert app.page.input_value("#year") == "2025"
    assert app.list_names() == ["Andor"]
    app.page.select_option("#user", "u2")
    app.settle()
    assert app.page.input_value("#year") == "2025"
    app.reload()
    assert app.page.input_value("#year") == "2026"


def test_default_year_comes_from_the_viewers_clock(open_app, movies):
    app = open_app(now="2025-07-01T12:00:00Z")
    assert app.page.input_value("#year") == "2025"
    assert app.list_names() == ["Old Two", "Old One"]


def test_show_appears_in_each_year_it_was_watched(open_app, fake):
    fake.episode("Severance", utc("2026-02-01 20:00"), 2, 1, "Hello, Ms. Cobel")
    fake.episode("Severance", utc("2025-03-01 20:00"), 1, 9, "The We We Are")
    fake.episode("Severance", utc("2025-02-01 20:00"), 1, 1, "Good News About Hell")
    fake.episode("Andor", utc("2025-06-01 20:00"), 1, 1, "Kassa")
    app = open_app().click("#tab-shows")
    assert app.list_rows() == [("Severance", "S02E01 · Hello, Ms. Cobel", "Feb 1, 2026")]
    app.year(2025)
    assert app.list_rows() == [
        ("Andor", "S01E01 · Kassa", "Jun 1, 2025"),
        ("Severance", "S01E09 · The We We Are", "Mar 1, 2025"),
    ]
    assert app.list_numbers() == [2, 1]
    assert app.status() == "2 shows in 2025"
    app.year("all")
    assert app.list_names() == ["Severance", "Andor"]
    assert app.list_numbers() == [2, 1]


def test_changing_settings_while_loading_applies_when_done(open_app, fake, movies):
    fake.episode("Andor", utc("2025-03-01 20:00"))
    fake.episode("Andor", utc("2026-03-01 20:00"))
    app = open_app()
    fake.hold = lambda path, q: q.get("includeItemTypes") == "Episode"
    app.page.click("#tab-shows")
    app.page.select_option("#year", "2025")
    app.page.click("#view-table")
    fake.hold = None
    fake.release()
    app.settle()
    assert app.page.input_value("#year") == "2025"
    assert app.csv_rows() == [("1", "Andor", "Mar 1, 2025")]
    assert app.status() == "1 show in 2025"
