"""Shared fixtures: a fake Jellyfin API and a helper for driving lastwatched.html.

Every request the page makes to http://jf.test is answered by FakeJellyfin, so the
tests need no real server. Each test gets a fresh fake; set its data before opening
the page.
"""

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

# LASTWATCHED_PAGE lets you point the suite at another copy of the page.
PAGE_FILE = Path(os.environ.get("LASTWATCHED_PAGE")
                 or Path(__file__).resolve().parent.parent / "lastwatched.html")
ORIGIN = "http://jf.test"
PAGE_URL = f"{ORIGIN}/web/lastwatched.html"
NOW = "2026-12-06T12:00:00Z"   # the browser's clock in tests; the default year is 2026


def utc(text):
    """'2026-12-05 20:00' -> Jellyfin-style ISO timestamp in UTC."""
    return datetime.strptime(text, "%Y-%m-%d %H:%M").strftime("%Y-%m-%dT%H:%M:%S.0000000Z")


def hours_before(start, hours):
    """ISO timestamp `hours` before `start` ('YYYY-MM-DD HH:MM', UTC)."""
    base = datetime.strptime(start, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
    return (base - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%S.0000000Z")


@dataclass
class FakeJellyfin:
    users: list = field(default_factory=lambda: [
        {"Id": "u2", "Name": "Bob"}, {"Id": "u1", "Name": "Alice"}])
    me: str = "u1"
    admin: bool = True
    token_valid: bool = True
    movies: list = field(default_factory=list)
    episodes: list = field(default_factory=list)
    series_years: dict = field(default_factory=dict)
    requests: list = field(default_factory=list)   # (path, params) for every API call
    fail: object = None    # optional fn(path, params) -> HTTP status to fail with, or None
    hold: object = None    # optional fn(path, params) -> True to leave the request pending
    held: list = field(default_factory=list)

    def movie(self, name, played, year=None, id=None):
        self.movies.append({"Id": id or f"m{len(self.movies)}", "Name": name,
                            "ProductionYear": year, "UserData": {"LastPlayedDate": played}})

    def episode(self, series, played, season=1, number=1, name="Episode", series_id=None):
        self.episodes.append({"Id": f"e{len(self.episodes)}", "SeriesId": series_id or f"s-{series}",
                              "SeriesName": series, "ParentIndexNumber": season,
                              "IndexNumber": number, "Name": name,
                              "UserData": {"LastPlayedDate": played}})

    def item_requests(self, kind):
        """Params of /Items list requests for one item type ("Movie" or "Episode")."""
        return [q for path, q in self.requests if path == "/Items" and q.get("includeItemTypes") == kind]

    def id_batches(self):
        """Sizes of the ?ids= lookups the page made, in order."""
        return [len(q["ids"].split(",")) for path, q in self.requests if path == "/Items" and "ids" in q]

    def release(self):
        """Answer every request that `hold` left pending."""
        held, self.held = self.held, []
        for route in held:
            self.respond(route)

    @staticmethod
    def parse(route):
        url = urlparse(route.request.url)
        return url.path, {k: v[0] for k, v in parse_qs(url.query).items()}

    # Route handler for everything under http://jf.test.
    def handle(self, route):
        path, q = self.parse(route)
        if path == "/web/lastwatched.html":
            return route.fulfill(body=PAGE_FILE.read_text(), content_type="text/html")
        if path.startswith("/Items/") and "/Images/" in path:
            return route.fulfill(status=404)
        self.requests.append((path, q))
        if self.hold and self.hold(path, q):
            return self.held.append(route)
        self.respond(route)

    # Answers like Jellyfin would for the calls the page makes.
    def respond(self, route):
        path, q = self.parse(route)
        if self.fail and (status := self.fail(path, q)):
            return route.fulfill(status=status, body="")
        if not self.token_valid:
            return route.fulfill(status=401, body="")
        if path == "/Users":
            return route.fulfill(json=self.users) if self.admin else route.fulfill(status=403, body="")
        if path == "/Users/Me":
            return route.fulfill(json=next(u for u in self.users if u["Id"] == self.me))
        if path == "/Items" and "ids" in q:
            ids = q["ids"].split(",")
            return route.fulfill(json={"Items": [
                {"Id": i, "ProductionYear": self.series_years.get(i)} for i in ids]})
        if path == "/Items":
            items = self.movies if q.get("includeItemTypes") == "Movie" else self.episodes
            items = sorted(items, key=lambda i: i["UserData"]["LastPlayedDate"], reverse=True)
            if "limit" in q:
                items = items[:int(q["limit"])]
            return route.fulfill(json={"Items": items, "TotalRecordCount": len(items)})
        return route.fulfill(status=500, body=f"FakeJellyfin: unexpected {path}")


class App:
    """A loaded lastwatched page plus helpers for reading it."""

    def __init__(self, page, fake):
        self.page = page
        self.fake = fake

    def settle(self):
        """Wait until the page has finished loading (no request in flight)."""
        self.page.wait_for_selector('#out[aria-busy="false"]')
        return self

    def click(self, selector):
        self.page.click(selector)
        return self.settle()

    def select(self, selector, value):
        self.page.select_option(selector, value)
        return self.settle()

    def reload(self):
        self.page.reload()
        return self.settle()

    def list_rows(self):
        """List view rows as (name, subtitle, date)."""
        return [(r.locator(".name").inner_text(),
                 r.locator(".sub").inner_text() if r.locator(".sub").count() else "",
                 r.locator(".when").inner_text())
                for r in self.page.locator(".row").all()]

    def list_names(self):
        return self.page.locator(".row .name").all_inner_texts()

    def csv_header(self):
        return self.page.locator("thead th").all_inner_texts()

    def list_numbers(self):
        return [int(n) for n in self.page.locator(".row .num").all_inner_texts()]

    def csv_rows(self):
        """CSV rows as (#, title (year), date completed)."""
        return [tuple(r.locator("td").all_inner_texts()) for r in self.page.locator("tbody tr").all()]

    def csv_titles(self):
        """CSV titles without the ' (Year)' suffix."""
        return [row[1].rsplit(" (", 1)[0] for row in self.csv_rows()]

    def years(self):
        """Year dropdown options, as shown."""
        return self.page.locator("#year option").all_inner_texts()

    def year(self, value):
        """Choose a year ("all" or e.g. 2025) and wait for the page to settle."""
        return self.select("#year", str(value))

    def text(self, selector):
        return self.page.inner_text(selector)

    def status(self):
        return self.text("#status")

    def message(self):
        return self.text("#out")

    def visible(self, selector):
        return self.page.is_visible(selector)


@pytest.fixture
def fake():
    return FakeJellyfin()


@pytest.fixture
def open_app(browser, fake):
    """open_app(timezone_id=..., locale=..., now=..., prefs=..., credentials=...) -> settled App.

    Fails the test if the page throws an uncaught JS error.
    """
    contexts, errors = [], []

    def _open(timezone_id="UTC", locale="en-US", now=NOW, prefs=None,
              credentials={"Servers": [{"AccessToken": "token", "UserId": "u1", "DateLastAccessed": 1}]}):
        context = browser.new_context(timezone_id=timezone_id, locale=locale,
                                      viewport={"width": 1000, "height": 700})
        contexts.append(context)
        context.clock.set_fixed_time(now)
        context.route(f"{ORIGIN}/**", fake.handle)
        # Seed storage once, so tests can change it and reload.
        seed = {"jellyfin_credentials": credentials, "lastwatched-jf": prefs}
        context.add_init_script(f"""
          if (!sessionStorage.getItem("seeded")) {{
            sessionStorage.setItem("seeded", "1");
            for (const [k, v] of Object.entries({json.dumps(seed)}))
              if (v !== null) localStorage.setItem(k, JSON.stringify(v));
          }}""")
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(PAGE_URL)
        return App(page, fake).settle()

    yield _open
    for context in contexts:
        context.close()
    assert errors == [], f"uncaught JS errors: {errors}"
