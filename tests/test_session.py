"""Startup: reading the web client's session, admin vs. regular users, expired sessions."""

from conftest import utc


def test_no_saved_session_asks_user_to_sign_in(open_app):
    app = open_app(credentials=None)
    assert app.message() == "No Jellyfin session found. Sign in to the web client first."


def test_expired_session_explains_how_to_fix_it(open_app, fake):
    fake.token_valid = False
    app = open_app()
    assert app.message() == ("Your Jellyfin session has expired. "
                             "Sign in to the web client again, then reload this page.")
    assert app.status() == ""


def test_session_expiring_while_browsing_shows_message(open_app, fake):
    fake.movie("Alien", utc("2026-11-20 20:00"))
    app = open_app()
    fake.token_valid = False
    app.click("#tab-shows")
    assert app.message().startswith("Your Jellyfin session has expired.")


def test_admin_sees_all_users_sorted_with_own_account_selected(open_app):
    app = open_app()
    assert app.page.locator("#user option").all_inner_texts() == ["Alice", "Bob"]
    assert app.page.input_value("#user") == "u1"
    assert app.page.is_enabled("#user")


def test_regular_user_sees_only_their_own_history(open_app, fake):
    fake.admin = False
    fake.movie("Alien", utc("2026-11-20 20:00"))
    app = open_app()
    assert app.page.locator("#user option").all_inner_texts() == ["Alice"]
    assert app.page.is_disabled("#user")
    assert app.list_names() == ["Alien"]


def test_choosing_another_user_loads_their_history(open_app, fake):
    fake.movie("Alien", utc("2026-11-20 20:00"))
    app = open_app()
    app.page.select_option("#user", "u2")
    app.settle()
    assert [q["userId"] for q in fake.item_requests("Movie")] == ["u1", "u2"]


def test_most_recently_used_server_session_is_used(open_app, fake):
    fake.movie("Alien", utc("2026-11-20 20:00"))
    open_app(credentials={"Servers": [
        {"AccessToken": "old", "UserId": "u2", "DateLastAccessed": 1},
        {"AccessToken": "new", "UserId": "u1", "DateLastAccessed": 2},
    ]})
    assert fake.item_requests("Movie")[0]["userId"] == "u1"


def test_unexpected_server_error_is_shown(open_app, fake):
    fake.fail = lambda path, q: 500 if path == "/Users" else None
    app = open_app()
    assert app.message() == "500 Internal Server Error on /Users"


def test_names_are_escaped(open_app, fake):
    fake.users = [{"Id": "u1", "Name": "<b>Alice</b>"}]
    fake.movie("Tom & Jerry <Movie>", utc("2026-11-20 20:00"))
    app = open_app()
    assert app.page.locator("#user option").inner_text() == "<b>Alice</b>"
    assert app.list_names() == ["Tom & Jerry <Movie>"]
