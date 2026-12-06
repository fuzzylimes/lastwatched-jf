"""How much history loads: all movies, the last 200 episodes for Shows, and Load all."""

import pytest

from conftest import hours_before


@pytest.fixture
def big_library(fake):
    for i in range(350):
        fake.movie(f"Movie {i}", hours_before("2026-12-01 00:00", i))
    # The last 200 episodes cover shows 0-49 (4 each). The full history of 430
    # episodes adds 230 more shows: 280 in all, so years are looked up in 3 batches.
    for i in range(430):
        show = i // 4 if i < 200 else 50 + (i - 200)
        fake.episode(f"Show {show}", hours_before("2026-12-01 00:00", i))


def test_all_movies_load_without_a_limit(open_app, fake, big_library):
    app = open_app()
    assert len(app.list_names()) == 350
    request = fake.item_requests("Movie")[0]
    assert "limit" not in request
    assert request["enableImages"] == "false"
    assert app.status() == ""
    assert not app.visible("#load-all")


def test_shows_load_quickly_from_last_200_episodes(open_app, fake, big_library):
    app = open_app().click("#tab-shows")
    assert len(app.list_names()) == 50
    assert fake.item_requests("Episode")[0]["limit"] == "200"
    assert app.status() == "From the last 200 episodes watched"
    assert app.visible("#load-all")


def test_no_load_all_when_history_fits(open_app, fake):
    fake.episode("Andor", hours_before("2026-12-01 00:00", 1))
    app = open_app().click("#tab-shows")
    assert app.status() == ""
    assert not app.visible("#load-all")


def test_load_all_builds_list_from_entire_history(open_app, fake, big_library):
    app = open_app().click("#tab-shows")
    fake.requests.clear()
    app.click("#load-all")
    assert len(app.list_names()) == 280
    assert app.status() == "All 430 episodes watched"
    assert not app.visible("#load-all")
    assert ["limit" in q for q in fake.item_requests("Episode")] == [False]
    assert fake.id_batches() == [100, 100, 80]


def test_full_history_is_kept_while_switching_tabs(open_app, fake, big_library):
    app = open_app().click("#tab-shows").click("#load-all")
    fake.requests.clear()
    app.click("#tab-movies").click("#tab-shows")
    assert fake.item_requests("Episode") == []
    assert len(app.list_names()) == 280
    assert not app.visible("#load-all")


def test_full_history_is_not_kept_across_reloads(open_app, big_library):
    app = open_app().click("#tab-shows").click("#load-all")
    app.reload().click("#tab-shows")
    assert len(app.list_names()) == 50
    assert app.visible("#load-all")


def test_failed_load_all_keeps_quick_list_and_offers_retry(open_app, fake, big_library):
    app = open_app().click("#tab-shows")
    fake.fail = lambda path, q: 500 if q.get("includeItemTypes") == "Episode" and "limit" not in q else None
    app.click("#load-all")
    assert len(app.list_names()) == 50
    assert app.status() == "Couldn't load full history"
    assert app.page.get_attribute("#status", "title") == "500 Internal Server Error on /Items"
    assert app.visible("#load-all")
    fake.fail = None
    assert len(app.click("#load-all").list_names()) == 280


def test_switching_tabs_during_load_all_abandons_it(open_app, fake, big_library):
    app = open_app().click("#tab-shows")
    fake.hold = lambda path, q: q.get("includeItemTypes") == "Episode" and "limit" not in q
    app.page.click("#load-all")
    app.click("#tab-movies")
    fake.release()
    app.page.wait_for_timeout(300)   # give the abandoned response time to (not) render
    assert len(app.list_names()) == 350
    assert app.list_names()[0] == "Movie 0"
    assert app.status() == ""


def test_slow_response_for_previous_tab_does_not_replace_current_one(open_app, fake, big_library):
    app = open_app()
    fake.hold = lambda path, q: q.get("includeItemTypes") == "Episode"
    app.page.click("#tab-shows")       # Shows request left pending
    app.click("#tab-movies")
    fake.release()                     # Shows answer arrives after switching back
    app.page.wait_for_timeout(300)
    assert len(app.list_names()) == 350
    assert app.status() == ""
    assert not app.visible("#load-all")
