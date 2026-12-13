"""Shared fixtures for the Milestone 3 tests (pytest + Playwright).   >>> ADAPT <<<

Fixtures provided by pytest-playwright: `page` (a fresh browser tab for every test).
Fixtures defined here:
  app_page   a page with a 10-second default timeout
  signed_in  a page already signed in as the test user
  unique     a random string, so that every test creates its own data
  api        a requests.Session authenticated with a bearer token
  new_memo   a function that creates a memo through the API and returns it (cleaned up afterwards)
"""
import os
import uuid

import pytest
import requests

BASE_URL = os.environ.get("APP_URL", "http://localhost:5230")
USER = os.environ.get("TEST_USER", "admin")
PASSWORD = os.environ.get("TEST_PASSWORD", "Admin12345!")


def api_signin(user=USER, password=PASSWORD):
    r = requests.post(f"{BASE_URL}/api/auth/signin",
                      json={"passwordCredentials": {"username": user, "password": password}}, timeout=10)
    r.raise_for_status()
    return r.json()["accessToken"]


@pytest.fixture
def unique():
    return uuid.uuid4().hex[:8]


@pytest.fixture
def app_page(page):
    page.set_default_timeout(10_000)
    page.set_viewport_size({"width": 1280, "height": 800})
    return page


@pytest.fixture
def signed_in(app_page):
    page = app_page
    page.goto(f"{BASE_URL}/auth")
    page.get_by_role("textbox", name="Username").fill(USER)
    page.get_by_role("textbox", name="Password").fill(PASSWORD)
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_url(f"{BASE_URL}/")
    return page


@pytest.fixture(scope="session")
def api():
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {api_signin()}"
    s.base = BASE_URL
    return s


@pytest.fixture
def new_memo(api):
    created = []

    def _create(content, visibility="PRIVATE"):
        r = api.post(f"{BASE_URL}/api/memos", json={"content": content, "visibility": visibility}, timeout=10)
        r.raise_for_status()
        created.append(r.json()["name"])
        return r.json()

    yield _create
    for name in created:                       # clean up the test data
        api.delete(f"{BASE_URL}/api/{name}", timeout=10)
