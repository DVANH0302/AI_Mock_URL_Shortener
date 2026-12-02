"""Tests for the demo web UI: page + static assets are served, redirects unaffected."""
from tests.conftest import signup


def test_ui_index_served(client):
    """GET / returns the HTML page containing a form."""
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "<form" in r.text


def test_ui_static_js_served(client):
    """GET /static/app.js returns the script."""
    assert client.get("/static/app.js").status_code == 200


def test_redirect_still_works_with_ui(client):
    """The static mount does not shadow the /{code} redirect."""
    h = signup(client)
    code = client.post("/urls", json={"long_url": "https://example.com/x"}, headers=h).json()["code"]
    assert client.get(f"/{code}").status_code == 302


def test_ui_has_rate_limit_demo_button(client):
    """R8 demo: the page has the burst button inside the demo tips."""
    assert 'id="burst-btn"' in client.get("/").text


def test_ui_js_keeps_long_url_after_shorten(client):
    """R8 demo: shorten() must not clear the input, or repeated clicks never reach the API."""
    assert 'long-url").value = ""' not in client.get("/static/app.js").text


def test_ui_login_form_has_no_minlength(client):
    """The shared login/register form must not block short passwords in the browser."""
    r = client.get("/")
    assert 'minlength' not in r.text
