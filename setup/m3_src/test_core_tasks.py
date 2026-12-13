"""End-to-end tests of the key tasks T1-T8 defined in Milestone 1.   >>> ADAPT <<<

Naming convention: test_t<task number>_<what> -> the notebook maps every test to its task.
"""
import re

import pytest
from playwright.sync_api import expect

from conftest import BASE_URL
from helpers import memo_card, open_memo_menu, wait_until

pytestmark = pytest.mark.ui


# T1 - Sign in ---------------------------------------------------------------
def test_t1_sign_in_success(signed_in):
    expect(signed_in.get_by_role("button", name="New memo")).to_be_visible()


def test_t1_sign_in_wrong_password_shows_error(app_page):
    page = app_page
    page.goto(f"{BASE_URL}/auth")
    page.get_by_role("textbox", name="Username").fill("admin")
    page.get_by_role("textbox", name="Password").fill("definitely-wrong")
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("alert")).to_contain_text("Incorrect username or password")
    expect(page).to_have_url(re.compile(r"/auth"))


# T2 - Create a memo with a tag -----------------------------------------------
def test_t2_create_memo_with_tag(signed_in, unique, api):
    page = signed_in
    editor = page.locator("main").get_by_role("textbox").first
    editor.click()
    page.keyboard.type(f"E2E memo {unique} #e2e")
    page.get_by_role("button", name="Save").click()
    card = memo_card(page, unique)
    expect(card).to_be_visible()
    expect(card.get_by_role("button", name="#e2e")).to_be_visible()
    # clean up through the API
    name = card.get_by_role("link").first.get_attribute("href").removeprefix("/")
    api.delete(f"{BASE_URL}/api/{name}", timeout=10)


def test_t2_save_disabled_for_empty_memo(signed_in):
    expect(signed_in.get_by_role("button", name="Save")).to_be_disabled()


# T3 - Filter by tag ----------------------------------------------------------
def test_t3_filter_by_tag(signed_in, unique, new_memo):
    page = signed_in
    new_memo(f"Tagged memo #tag{unique}")
    page.reload()
    page.get_by_role("button", name=re.compile(rf"^#tag{unique},")).click()
    expect(page).to_have_url(re.compile(rf"tagSearch.*tag{unique}"))
    expect(page.locator("article")).to_have_count(1)
    expect(memo_card(page, "Tagged memo")).to_be_visible()


# T4 - Search by text ---------------------------------------------------------
def test_t4_search_by_text(signed_in, unique, new_memo):
    page = signed_in
    new_memo(f"The needle{unique} is in this memo")
    page.reload()
    page.get_by_role("button", name="Search").click()
    page.get_by_role("textbox", name="Search Memos").fill(f"needle{unique}")
    page.keyboard.press("Enter")
    expect(page).to_have_url(re.compile("contentSearch"))
    expect(page.locator("article")).to_have_count(1)
    expect(memo_card(page, f"needle{unique}")).to_be_visible()


# T5 - Edit -------------------------------------------------------------------
def test_t5_edit_memo(signed_in, unique, new_memo, api):
    page = signed_in
    memo = new_memo(f"Original text {unique}")
    page.reload()
    open_memo_menu(page, unique, "Edit")
    editor = memo_card(page, unique).get_by_role("textbox").first
    editor.click()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type(f"Edited text {unique}")
    memo_card(page, unique).get_by_role("button", name="Update").click()
    expect(memo_card(page, f"Edited text {unique}")).to_be_visible()
    assert wait_until(lambda: api.get(f"{BASE_URL}/api/{memo['name']}").json()["content"] == f"Edited text {unique}")


# T6 - Delete -----------------------------------------------------------------
def test_t6_delete_memo_with_confirmation(signed_in, unique, new_memo, api):
    page = signed_in
    memo = new_memo(f"Memo to delete {unique}")
    page.reload()
    open_memo_menu(page, unique, "Delete")
    dialog = page.get_by_role("alertdialog")
    expect(dialog).to_contain_text("delete")
    dialog.get_by_role("button", name="Delete").click()
    expect(memo_card(page, unique)).to_have_count(0)
    assert api.get(f"{BASE_URL}/api/{memo['name']}").status_code == 404


# T7 - Pin and archive --------------------------------------------------------
def test_t7_pin_memo(signed_in, unique, new_memo, api):
    page = signed_in
    memo = new_memo(f"Memo to pin {unique}")
    page.reload()
    open_memo_menu(page, unique, "Pin")
    assert wait_until(lambda: api.get(f"{BASE_URL}/api/{memo['name']}").json()["pinned"] is True)


def test_t7_archive_memo(signed_in, unique, new_memo, api):
    page = signed_in
    memo = new_memo(f"Memo to archive {unique}")
    page.reload()
    open_memo_menu(page, unique, "Archive")
    expect(memo_card(page, unique)).to_have_count(0)
    assert wait_until(lambda: api.get(f"{BASE_URL}/api/{memo['name']}").json()["state"] == "ARCHIVED")
    page.goto(f"{BASE_URL}/archived")
    expect(memo_card(page, unique)).to_be_visible()


# T8 - Sign out ---------------------------------------------------------------
def test_t8_sign_out(signed_in):
    page = signed_in
    page.get_by_role("button", name=re.compile(r"^Account:")).click()
    page.get_by_role("button", name="Sign out").click()
    expect(page).to_have_url(re.compile(r"/auth"))
