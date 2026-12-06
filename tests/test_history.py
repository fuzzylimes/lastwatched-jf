"""How much history loads: all movies; for Shows, the last 200 episodes when that
covers the selected year, and the full history when it doesn't."""

import pytest

from conftest import hours_before


@pytest.fixture
def big_library(fake):
    for i in range(350):
        fake.movie(f"Movie {i}", hours_before("2026-12-01 00:00", i))
    # 430 episodes, newest first. The last 200 (the quick list) run from 2026 back
    # into 2025, so they cover all of 2026 but not all of 2025:
    #   episodes   0-119  2026, shows  0-29 (4 episodes each)
    #   episodes 120-199  2025, shows 30-49
    #   episodes 200-429  2024, shows 50-279 (1 each)
    for i in range(430):
        if i < 120:
            played, show = hours_before("2026-12-01 00:00", i), i // 4
        elif i < 200:
            played, show = hours_before("2025-12-01 00:00", i), i // 4
        else:
            played, show = hours_before("2024-12-01 00:00", i), 50 + (i - 200)
        fake.episode(f"Show {show}", played)


def full_history_requests(fake):
    return [q for q in fake.item_requests("Episode") if "limit" not in q]


def test_all_movies_load_without_a_limit(open_app, fake, big_library):
    app = open_app()
    assert len(app.list_names()) == 350
    request = fake.item_requests("Movie")[0]
    assert "limit" not in request
    assert request["enableImages"] == "false"
    assert app.status() == "350 movies in 2026"
    assert not app.visible("#load-all")


def test_shows_use_quick_list_when_it_covers_the_year(open_app, fake, big_library):
    app = open_app().click("#tab-shows")
    assert len(app.list_names()) == 30
    assert [q.get("limit") for q in fake.item_requests("Episode")] == ["200"]
    assert app.status() == "30 shows in 2026"
    assert app.years() == ["All years", "2026", "2025"]
    assert app.visible("#load-all")
    assert app.text("#load-all") == "Load all years"


def test_year_older_than_quick_list_loads_full_history(open_app, fake, big_library):
    app = open_app().click("#tab-shows").year(2025)
    assert len(full_history_requests(fake)) == 1
    assert len(app.list_names()) == 20
    assert app.status() == "20 shows in 2025"
    assert app.years() == ["All years", "2026", "2025", "2024"]
    assert not app.visible("#load-all")


def test_all_years_loads_full_history(open_app, fake, big_library):
    app = open_app().click("#tab-shows").year("all")
    assert len(full_history_requests(fake)) == 1
    assert len(app.list_names()) == 280
    assert app.status() == "280 shows"


def test_quick_list_not_reaching_start_of_year_loads_full_history(open_app, fake):
    for i in range(250):   # all in Nov 2026: the last 200 don't reach back to Jan 1
        fake.episode(f"Show {i}", hours_before("2026-12-01 00:00", i))
    app = open_app().click("#tab-shows")
    assert len(full_history_requests(fake)) == 1
    assert len(app.list_names()) == 250
    assert not app.visible("#load-all")


def test_no_load_all_when_history_fits(open_app, fake):
    fake.episode("Andor", hours_before("2026-12-01 00:00", 1))
    app = open_app().click("#tab-shows")
    assert app.status() == "1 show in 2026"
    assert not app.visible("#load-all")
    assert full_history_requests(fake) == []


def test_load_all_years_adds_older_years(open_app, fake, big_library):
    app = open_app().click("#tab-shows")
    fake.requests.clear()
    app.click("#load-all")
    assert app.years() == ["All years", "2026", "2025", "2024"]
    assert len(app.list_names()) == 30       # still showing 2026
    assert app.status() == "30 shows in 2026"
    assert not app.visible("#load-all")
    assert len(full_history_requests(fake)) == 1
    assert fake.id_batches() == [100, 100, 30]   # only shows not already looked up


def test_full_history_is_kept_while_switching_tabs(open_app, fake, big_library):
    app = open_app().click("#tab-shows").click("#load-all")
    fake.requests.clear()
    app.click("#tab-movies").click("#tab-shows")
    assert fake.item_requests("Episode") == []
    assert app.years() == ["All years", "2026", "2025", "2024"]
    assert not app.visible("#load-all")


def test_full_history_is_not_kept_across_reloads(open_app, big_library):
    app = open_app().click("#tab-shows").click("#load-all")
    app.reload().click("#tab-shows")
    assert app.years() == ["All years", "2026", "2025"]
    assert app.visible("#load-all")


def test_failed_load_all_keeps_quick_list_and_offers_retry(open_app, fake, big_library):
    app = open_app().click("#tab-shows")
    fake.fail = lambda path, q: 500 if q.get("includeItemTypes") == "Episode" and "limit" not in q else None
    app.click("#load-all")
    assert len(app.list_names()) == 30
    assert app.status() == "Couldn't load full history"
    assert app.page.get_attribute("#status", "title") == "500 Internal Server Error on /Items"
    assert app.visible("#load-all")
    fake.fail = None
    app.click("#load-all")
    assert app.years()[-1] == "2024"


def test_failed_automatic_load_falls_back_to_quick_list(open_app, fake, big_library):
    app = open_app().click("#tab-shows")
    fake.fail = lambda path, q: 500 if q.get("includeItemTypes") == "Episode" and "limit" not in q else None
    app.year(2025)
    assert app.status() == "Couldn't load full history"
    assert app.visible("#load-all")
    assert len(app.list_names()) == 20   # what the quick list has for 2025


def test_switching_tabs_during_load_all_abandons_it(open_app, fake, big_library):
    app = open_app().click("#tab-shows")
    fake.hold = lambda path, q: q.get("includeItemTypes") == "Episode" and "limit" not in q
    app.page.click("#load-all")
    app.click("#tab-movies")
    fake.release()
    app.page.wait_for_timeout(300)   # give the abandoned response time to (not) render
    assert len(app.list_names()) == 350
    assert app.status() == "350 movies in 2026"


def test_slow_response_for_previous_tab_does_not_replace_current_one(open_app, fake, big_library):
    app = open_app()
    fake.hold = lambda path, q: q.get("includeItemTypes") == "Episode"
    app.page.click("#tab-shows")       # Shows request left pending
    app.click("#tab-movies")
    fake.release()                     # Shows answer arrives after switching back
    app.page.wait_for_timeout(300)
    assert len(app.list_names()) == 350
    assert app.status() == "350 movies in 2026"
    assert not app.visible("#load-all")
