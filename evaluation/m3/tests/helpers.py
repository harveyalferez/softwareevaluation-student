"""Page helpers shared by the UI tests (hand-written and AI-generated).   >>> ADAPT <<<

Import them in a test file with:  from helpers import memo_card, open_memo_menu, wait_until
"""
import time


def memo_card(page, text):
    """The <article> element of the memo that contains `text`."""
    return page.locator("article").filter(has_text=text)


def open_memo_menu(page, text, item):
    """Open the '...' (More) menu of the memo that contains `text` and click the menu item `item`
    (one of: Edit, Pin, Archive, Open, Copy, Delete)."""
    memo_card(page, text).get_by_role("button", name="More").click()
    page.get_by_role("menuitem", name=item).click()


def wait_until(fn, timeout=5):
    """Poll fn() until it returns True or the timeout (seconds) expires."""
    end = time.time() + timeout
    while time.time() < end:
        if fn():
            return True
        time.sleep(0.25)
    return False
