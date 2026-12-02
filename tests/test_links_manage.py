"""List, view, update, delete own links (spec R5-R7; T26-T41, RF5)."""
import pytest

from tests.conftest import signup


def create(client, headers, url="https://example.com"):
    return client.post("/urls", json={"long_url": url}, headers=headers).json()


@pytest.fixture
def a(client):
    return signup(client, "a@x.com")


@pytest.fixture
def b(client):
    return signup(client, "b@x.com")


def test_redirect_after_delete_404(client, a):
    """T26: deleted link -> 204, then redirect is 404."""
    code = create(client, a)["code"]
    assert client.delete(f"/urls/{code}", headers=a).status_code == 204
    assert client.get(f"/{code}").status_code == 404


def test_redirect_after_update(client, a):
    """T27: redirect follows the updated long_url."""
    code = create(client, a)["code"]
    client.put(f"/urls/{code}", json={"long_url": "https://new.com"}, headers=a)
    r = client.get(f"/{code}")
    assert r.status_code == 302
    assert r.headers["location"] == "https://new.com"


def test_list_only_own(client, a, b):
    """T28: list shows only the caller's links; total counts only theirs."""
    codes_a = {create(client, a)["code"] for _ in range(2)}
    create(client, b)
    ra = client.get("/urls", headers=a).json()
    assert ra["total"] == 2
    assert {i["code"] for i in ra["items"]} == codes_a
    assert client.get("/urls", headers=b).json()["total"] == 1


def test_list_empty(client, a):
    """T29: empty list shape with default limit/offset."""
    r = client.get("/urls", headers=a)
    assert r.json() == {"items": [], "limit": 20, "offset": 0, "total": 0}


def test_list_pagination_newest_first(client, a):
    """T30: newest first; limit=2&offset=2 over c1..c5 gives [c3, c2]."""
    c = [create(client, a)["code"] for _ in range(5)]
    r = client.get("/urls?limit=2&offset=2", headers=a).json()
    assert [i["code"] for i in r["items"]] == [c[2], c[1]]
    assert r["total"] == 5


@pytest.mark.parametrize("qs", ["limit=0", "limit=101", "offset=-1", "limit=abc"])
def test_list_bad_params(client, a, qs):
    """T31/RF5: out-of-range or non-integer paging params -> 422 invalid_param."""
    r = client.get(f"/urls?{qs}", headers=a)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_param"


def test_view_own(client, a):
    """T32: owner can view own link."""
    link = create(client, a)
    r = client.get(f"/urls/{link['code']}", headers=a)
    assert r.status_code == 200
    assert r.json()["code"] == link["code"]
    assert r.json()["long_url"] == link["long_url"]


def test_view_other_users(client, a, b):
    """T33: viewing someone else's link -> 403 forbidden."""
    code = create(client, a)["code"]
    r = client.get(f"/urls/{code}", headers=b)
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden"


def test_view_unknown(client, a):
    """T34: unknown code -> 404."""
    assert client.get("/urls/ZZZZZZZ", headers=a).status_code == 404


def test_update_ok(client, a):
    """T35: update changes long_url, code unchanged."""
    code = create(client, a)["code"]
    r = client.put(f"/urls/{code}", json={"long_url": "https://new.com"}, headers=a)
    assert r.status_code == 200
    assert r.json()["code"] == code
    assert r.json()["long_url"] == "https://new.com"


def test_update_same_url_ok(client, a):
    """Spec §4: updating a link to its own current long_url is allowed (200, unchanged)."""
    link = create(client, a)
    r = client.put(f"/urls/{link['code']}", json={"long_url": link["long_url"]}, headers=a)
    assert r.status_code == 200
    assert (r.json()["code"], r.json()["long_url"]) == (link["code"], link["long_url"])


def test_update_invalid_unchanged(client, a):
    """T36: invalid long_url -> 422 invalid_url, link unchanged."""
    link = create(client, a)
    r = client.put(f"/urls/{link['code']}", json={"long_url": "ftp://x"}, headers=a)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_url"
    assert client.get(f"/urls/{link['code']}", headers=a).json()["long_url"] == link["long_url"]


def test_update_other_users_unchanged(client, a, b):
    """T37: updating someone else's link -> 403, link unchanged."""
    link = create(client, a)
    r = client.put(f"/urls/{link['code']}", json={"long_url": "https://new.com"}, headers=b)
    assert r.status_code == 403
    assert client.get(f"/urls/{link['code']}", headers=a).json()["long_url"] == link["long_url"]


def test_update_unknown(client, a):
    """T38: updating an unknown code -> 404."""
    r = client.put("/urls/ZZZZZZZ", json={"long_url": "https://new.com"}, headers=a)
    assert r.status_code == 404


def test_delete_own(client, a):
    """T39: delete -> 204 empty body; link then 404."""
    code = create(client, a)["code"]
    r = client.delete(f"/urls/{code}", headers=a)
    assert r.status_code == 204
    assert r.content == b""
    assert client.get(f"/urls/{code}", headers=a).status_code == 404


def test_delete_other_users(client, a, b):
    """T40: deleting someone else's link -> 403, redirect still works."""
    code = create(client, a)["code"]
    assert client.delete(f"/urls/{code}", headers=b).status_code == 403
    assert client.get(f"/{code}").status_code == 302


def test_delete_twice(client, a):
    """T41: second delete -> 404."""
    code = create(client, a)["code"]
    client.delete(f"/urls/{code}", headers=a)
    assert client.delete(f"/urls/{code}", headers=a).status_code == 404
