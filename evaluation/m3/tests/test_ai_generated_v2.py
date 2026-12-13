import re
from playwright.sync_api import expect
from conftest import BASE_URL
from helpers import memo_card, open_memo_menu, wait_until

# AI1: The Save button is disabled while the memo editor is empty and becomes enabled after typing some text.
def test_ai1_save_button_enabled(signed_in, unique, new_memo):
    page = signed_in
    memo = new_memo(f"Original text {unique}")
    page.reload()
    open_memo_menu(page, unique, "Edit")
    editor = memo_card(page, unique).get_by_role("textbox").first
    editor.click()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("")
    expect(memo_card(page, unique).get_by_role("button", name="Save")).to_be_disabled()
    page.keyboard.type("Some text")
    expect(memo_card(page, unique).get_by_role("button", name="Save")).to_be_enabled()

# AI2: A memo whose content is a Markdown task list ('- [ ] buy bread') is shown with a checkbox.
def test_ai2_task_list_checkbox(signed_in, unique, new_memo):
    page = signed_in
    memo = new_memo(f"- [ ] buy bread {unique}")
    page.reload()
    memo_card(page, unique).get_by_role("button", name="More").click()
    expect(page.locator("input[type='checkbox']")).to_be_visible()

# AI3: The 'Open' item of a memo's '...' (More) menu navigates to a URL that contains /memos/.
def test_ai3_open_memo_navigation(signed_in, unique, new_memo):
    page = signed_in
    memo = new_memo(f"Open memo {unique}")
    page.reload()
    open_memo_menu(page, unique, "Open")
    expect(page).to_have_url(re.compile(r"/memos/"))

# AI4: After archiving a memo with the 'Archive' menu item, the memo is listed on the /archived page.
def test_ai4_archive_memo(signed_in, unique, new_memo):
    page = signed_in
    memo = new_memo(f"Archive memo {unique}")
    page.reload()
    open_memo_menu(page, unique, "Archive")
    page.goto(f"{BASE_URL}/archived")
    expect(memo_card(page, unique)).to_be_visible()

# AI5: Clicking a #tag button inside a memo filters the timeline so that the URL contains 'tagSearch'.
def test_ai5_tag_filter(signed_in, unique, new_memo):
    page = signed_in
    memo = new_memo(f"#tag {unique}")
    page.reload()
    page.get_by_role("button", name="#tag").click()
    expect(page).to_have_url(re.compile(r"tagSearch"))

# AI6: On the sign-in page, clicking the theme button 'Dark' changes the <html> element (a 'dark' class or attribute).
def test_ai6_dark_theme(signed_in):
    page = signed_in
    page.goto(f"{BASE_URL}/auth")
    page.get_by_role("button", name="Dark").click()
    expect(page.locator("html")).to_have_class("dark")
