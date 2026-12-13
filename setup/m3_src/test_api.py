"""Functional tests of the REST API.   >>> ADAPT <<<"""
import pytest
import requests

from conftest import BASE_URL, api_signin

pytestmark = pytest.mark.api


def test_api_requires_authentication():
    assert requests.get(f"{BASE_URL}/api/memos", timeout=10).status_code == 401
    assert requests.post(f"{BASE_URL}/api/memos", json={"content": "x"}, timeout=10).status_code == 401


def test_api_wrong_password_is_rejected():
    r = requests.post(f"{BASE_URL}/api/auth/signin",
                      json={"passwordCredentials": {"username": "admin", "password": "wrong"}}, timeout=10)
    assert r.status_code in (400, 401)
    assert "accessToken" not in r.text


def test_api_memo_crud(api, unique):
    r = api.post(f"{BASE_URL}/api/memos", json={"content": f"crud {unique} #api"}, timeout=10)
    assert r.status_code == 200
    memo = r.json()
    assert memo["tags"] == ["api"] and memo["visibility"] == "PRIVATE"
    assert api.get(f"{BASE_URL}/api/{memo['name']}").json()["content"] == f"crud {unique} #api"
    r = api.patch(f"{BASE_URL}/api/{memo['name']}", params={"updateMask": "content"},
                  json={"content": f"updated {unique}"}, timeout=10)
    assert r.status_code == 200 and r.json()["content"] == f"updated {unique}"
    assert api.delete(f"{BASE_URL}/api/{memo['name']}").status_code == 200
    assert api.get(f"{BASE_URL}/api/{memo['name']}").status_code == 404


def test_api_rejects_empty_memo(api):
    """The UI refuses to save an empty memo ('Content, attachment, or file required').
    The API should enforce the same rule."""
    r = api.post(f"{BASE_URL}/api/memos", json={"content": ""}, timeout=10)
    if r.status_code == 200:                         # clean up before failing
        api.delete(f"{BASE_URL}/api/{r.json()['name']}")
    assert r.status_code == 400, f"empty memo accepted with HTTP {r.status_code}"


def test_api_tag_extraction(api, new_memo):
    memo = new_memo("Several tags #alpha #beta and #gamma")
    assert sorted(memo["tags"]) == ["alpha", "beta", "gamma"]


def test_api_private_memo_hidden_from_other_users(api, new_memo, unique):
    memo = new_memo(f"Secret of the admin {unique}")
    # create a second, regular user (ignore 'already exists')
    api.post(f"{BASE_URL}/api/users", json={"username": "e2ereader", "password": "Reader12345!", "role": "USER"},
             timeout=10)
    other = {"Authorization": f"Bearer {api_signin('e2ereader', 'Reader12345!')}"}
    r = requests.get(f"{BASE_URL}/api/{memo['name']}", headers=other, timeout=10)
    assert r.status_code in (403, 404), f"private memo readable by another user (HTTP {r.status_code})"
    listing = requests.get(f"{BASE_URL}/api/memos?pageSize=100", headers=other, timeout=10).json()
    assert all(m["name"] != memo["name"] for m in listing.get("memos", []))
