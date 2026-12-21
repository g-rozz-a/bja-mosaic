import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from bja_mosaic.web import create_app
from bja_mosaic.web.security import LoginLimiter, code_matches, generate_code

CODE = "test-code-1234"
H = {"X-Mosaic": "1"}


@pytest.fixture()
def client(tmp_path):
    app = create_app(tmp_path, access_code=CODE)
    with TestClient(app, base_url="http://testserver") as c:
        yield c


@pytest.fixture()
def signed_in(client):
    r = client.post("/login", data={"code": CODE}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/"
    return client


def photo_bytes() -> bytes:
    img = Image.new("L", (200, 160), 255)
    ImageDraw.Draw(img).ellipse([40, 30, 160, 130], fill=0)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ----- sign-in and protection ------------------------------------------------------------


def test_everything_needs_sign_in(client):
    assert client.get("/", follow_redirects=False).headers["location"] == "/login"
    assert client.get("/static/editor.js", follow_redirects=False).status_code == 303
    assert client.get("/api/projects").status_code == 401
    assert client.get("/login").status_code == 200
    assert "Tidy Mosaics" in client.get("/login").text
    assert client.get("/static/style.css").status_code == 200
    assert client.get("/static/logo.png").status_code == 200
    assert client.get("/static/login.jpg").status_code == 200
    assert client.get("/static/empty.jpg", follow_redirects=False).status_code == 303


def test_api_docs_are_off(signed_in):
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert signed_in.get(path).status_code == 404


def test_wrong_code_is_refused_and_rate_limited(client):
    for _ in range(8):
        r = client.post("/login", data={"code": "nope-nope"}, follow_redirects=False)
        assert r.headers["location"] == "/login?e=1"
    r = client.post("/login", data={"code": CODE}, follow_redirects=False)
    assert r.headers["location"] == "/login?e=2"  # locked out even with the right code


def test_session_cookie_flags(client):
    r = client.post("/login", data={"code": CODE}, follow_redirects=False)
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie


def test_logout_ends_session(signed_in):
    signed_in.post("/logout")
    assert signed_in.get("/api/projects").status_code == 401


def test_security_headers(signed_in):
    r = signed_in.get("/")
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["x-content-type-options"] == "nosniff"


def test_api_writes_need_header_and_same_origin(signed_in):
    body = {"name": "x", "width": 10, "rows": 10}
    assert signed_in.post("/api/projects/blank", json=body).status_code == 403
    r = signed_in.post("/api/projects/blank", json=body, headers={**H, "Origin": "http://evil.example"})
    assert r.status_code == 403
    assert signed_in.post("/api/projects/blank", json=body, headers=H).status_code == 200


def test_code_helpers():
    code = generate_code()
    assert len(code) == 14 and code.count("-") == 2
    assert code_matches(code.upper(), code)
    lim = LoginLimiter(max_failures=2, window=60)
    lim.fail("a"); lim.fail("a")
    assert lim.blocked("a") and not lim.blocked("b")


def test_code_file_created_private(tmp_path, monkeypatch):
    monkeypatch.delenv("MOSAIC_ACCESS_CODE", raising=False)
    app = create_app(tmp_path)
    path = tmp_path / "access-code.txt"
    assert path.read_text().strip() == app.state.access_code
    assert (path.stat().st_mode & 0o077) == 0
    assert create_app(tmp_path).state.access_code == app.state.access_code


# ----- projects ---------------------------------------------------------------------------


def test_blank_project_round_trip(signed_in):
    p = signed_in.post("/api/projects/blank", json={"name": "Swatch", "width": 8, "rows": 6}, headers=H).json()
    assert len(p["chart"]) == 6 and p["chart"][-1] == "........"
    pat = signed_in.get(f"/api/projects/{p['id']}/pattern").json()
    assert pat["ok"] and len(pat["rows"]) == 6
    assert [x["name"] for x in signed_in.get("/api/projects").json()] == ["Swatch"]


def test_edit_check_and_fix(signed_in):
    p = signed_in.post("/api/projects/blank", json={"name": "S", "width": 6, "rows": 4}, headers=H).json()
    bad = ["######", "..#...", "##.###", "......"]
    r = signed_in.put(f"/api/projects/{p['id']}", json={"chart": bad}, headers=H)
    assert r.status_code == 200
    pat = signed_in.get(f"/api/projects/{p['id']}/pattern").json()
    assert not pat["ok"] and pat["problems"][0]["rule"] == "stacked-mdc"
    fixed = signed_in.post(f"/api/projects/{p['id']}/fix", headers=H).json()
    assert len(fixed["changed"]) == 1
    assert signed_in.get(f"/api/projects/{p['id']}/pattern").json()["ok"]


def test_settings_current_row_and_validation(signed_in):
    p = signed_in.post("/api/projects/blank", json={"name": "S", "width": 6, "rows": 6}, headers=H).json()
    url = f"/api/projects/{p['id']}"
    settings = {**p["settings"], "technique": "reversible", "color_names": ["Cream", "Navy"]}
    assert signed_in.put(url, json={"settings": settings, "current_row": 99}, headers=H).json()["current_row"] == 6
    pat = signed_in.get(url + "/pattern").json()
    assert pat["back"] is not None and pat["rows"][1]["color"] == "Navy"
    assert signed_in.put(url, json={"chart": ["..x..."] * 4}, headers=H).status_code == 422
    bad_hex = {**settings, "color_hex": ["red", "#000000"]}
    assert signed_in.put(url, json={"settings": bad_hex}, headers=H).status_code == 422


def test_bad_ids_and_delete(signed_in):
    assert signed_in.get("/api/projects/../../etc/passwd").status_code == 404
    assert signed_in.get("/api/projects/" + "0" * 32).status_code == 404
    p = signed_in.post("/api/projects/blank", json={"name": "S", "width": 6, "rows": 6}, headers=H).json()
    assert signed_in.delete(f"/api/projects/{p['id']}", headers=H).status_code == 204
    assert signed_in.get(f"/api/projects/{p['id']}").status_code == 404


def test_from_photo_with_text(signed_in):
    r = signed_in.post(
        "/api/projects/from-photo",
        files={"photo": ("pic.png", photo_bytes(), "image/png")},
        data={"name": "Moon", "width": "60", "text": "Braden", "text_height": "7", "text_box": "1",
              "text_placement": "overlay"},
        headers=H,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["project"]["chart"][0]) == 60
    assert len(body["before"]) == len(body["project"]["chart"])
    pid = body["project"]["id"]
    assert signed_in.get(f"/api/projects/{pid}/pattern").json()["ok"]


def test_from_photo_rejects_junk_and_bad_options(signed_in):
    junk = signed_in.post("/api/projects/from-photo", files={"photo": ("x.png", b"not an image", "image/png")},
                          data={"name": "x", "width": "40"}, headers=H)
    assert junk.status_code == 400
    too_long = signed_in.post("/api/projects/from-photo", files={"photo": ("p.png", photo_bytes(), "image/png")},
                              data={"name": "x", "width": "20", "text": "MUCH TOO LONG TEXT"}, headers=H)
    assert too_long.status_code == 400
    bad_pos = signed_in.post("/api/projects/from-photo", files={"photo": ("p.png", photo_bytes(), "image/png")},
                             data={"name": "x", "width": "40", "text": "A", "text_position": "nowhere"}, headers=H)
    assert bad_pos.status_code == 422


def test_pages_load_when_signed_in(signed_in):
    for page in ("/", "/editor", "/follow", "/print"):
        r = signed_in.get(page)
        assert r.status_code == 200 and "<!DOCTYPE html>" in r.text


def test_from_photo_text_band_adds_rows(signed_in):
    common = {"name": "Moon", "width": "60", "rows": "40"}
    files = {"photo": ("pic.png", photo_bytes(), "image/png")}
    plain = signed_in.post("/api/projects/from-photo", files=files, data=common, headers=H).json()
    files = {"photo": ("pic.png", photo_bytes(), "image/png")}
    band = signed_in.post("/api/projects/from-photo", files=files, headers=H,
                          data={**common, "text": "Braden", "text_height": "7"}).json()
    assert len(band["project"]["chart"]) > len(plain["project"]["chart"])
    bad = signed_in.post("/api/projects/from-photo", files={"photo": ("p.png", photo_bytes(), "image/png")},
                         headers=H, data={**common, "text": "A", "text_placement": "sideways"})
    assert bad.status_code == 422


def color_photo_bytes() -> bytes:
    img = Image.new("RGB", (160, 120), (30, 60, 160))
    ImageDraw.Draw(img).ellipse([40, 20, 120, 100], fill=(250, 200, 40))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_color_suggestion_endpoint(signed_in):
    r = signed_in.post("/api/photo/colors", files={"photo": ("p.png", color_photo_bytes(), "image/png")},
                       headers=H)
    assert r.status_code == 200
    body = r.json()
    a = [int(body["color_a"][i:i + 2], 16) for i in (1, 3, 5)]
    assert a[2] > a[0]  # blue background
    assert body["contrast"] > 2
    swapped = signed_in.post("/api/photo/colors", data={"light": "A"}, headers=H,
                             files={"photo": ("p.png", color_photo_bytes(), "image/png")}).json()
    assert swapped["color_a"] == body["color_b"]
    assert signed_in.post("/api/photo/colors", headers=H,
                          files={"photo": ("x.png", b"junk", "image/png")}).status_code == 400


def test_new_project_uses_photo_colors_or_chosen_ones(signed_in):
    files = {"photo": ("p.png", color_photo_bytes(), "image/png")}
    auto = signed_in.post("/api/projects/from-photo", files=files, headers=H,
                          data={"name": "Blue", "width": "40"}).json()
    assert auto["project"]["settings"]["color_hex"] == list(auto["suggested_colors"])
    files = {"photo": ("p.png", color_photo_bytes(), "image/png")}
    chosen = signed_in.post("/api/projects/from-photo", files=files, headers=H,
                            data={"name": "Mine", "width": "40", "color_a": "#112233", "color_b": "#ffeedd"}).json()
    assert chosen["project"]["settings"]["color_hex"] == ["#112233", "#ffeedd"]
    files = {"photo": ("p.png", color_photo_bytes(), "image/png")}
    bad = signed_in.post("/api/projects/from-photo", files=files, headers=H,
                         data={"name": "Bad", "width": "40", "color_a": "red", "color_b": "#ffeedd"})
    assert bad.status_code == 422


def test_patterns_saved_with_british_spelling_still_load(tmp_path):
    import json
    from bja_mosaic.web.models import Project

    old = {
        "id": "a" * 32, "name": "Old", "chart": ["....", "####", "...."[:4], "####"][::-1],
        "settings": {"colour_hex": ["#111111", "#eeeeee"], "colour_names": ["Colour A", "Navy"]},
        "current_row": 1, "created": "2026-12-21T00:00:00+00:00", "updated": "2026-12-21T00:00:00+00:00",
    }
    p = Project.model_validate_json(json.dumps(old))
    assert p.settings.color_hex == ("#111111", "#eeeeee")
    assert p.settings.color_names == ("Color A", "Navy")


def test_photo_preview_converts_without_saving(signed_in):
    files = {"photo": ("p.png", color_photo_bytes(), "image/png")}
    r = signed_in.post("/api/photo/preview", files=files, headers=H,
                       data={"width": "40", "style": "detailed", "detail": "2", "plain_background": "true"})
    assert r.status_code == 200
    body = r.json()
    assert len(body["chart"][0]) == 40 and set("".join(body["chart"])) <= {".", "#"}
    assert body["contrast"] >= 3.5
    assert signed_in.get("/api/projects").json() == []  # nothing stored
    files = {"photo": ("p.png", color_photo_bytes(), "image/png")}
    bad = signed_in.post("/api/photo/preview", files=files, headers=H, data={"width": "40", "style": "cartoon"})
    assert bad.status_code == 422
    files = {"photo": ("p.png", color_photo_bytes(), "image/png")}
    old = signed_in.post("/api/projects/from-photo", files=files, headers=H,
                         data={"name": "Old way", "width": "40", "style": "silhouette"})
    assert old.status_code == 200


# ----- desktop (Mac app) mode ------------------------------------------------------------


def test_desktop_mode_signs_in_only_with_the_launch_secret(tmp_path):
    token = "t" * 40
    app = create_app(tmp_path, desktop_token=token)
    with TestClient(app, base_url="http://testserver") as c:
        assert c.get("/", follow_redirects=False).headers["location"] == "/login"
        assert c.get("/desktop-login?token=wrong", follow_redirects=False).status_code == 403
        assert c.get("/", follow_redirects=False).status_code == 303
        r = c.get(f"/desktop-login?token={token}", follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/"
        assert c.get("/").status_code == 200
        assert c.get("/api/app-info").json() == {"desktop": True}
    assert not (tmp_path / "access-code.txt").exists()  # no access code in the Mac app
    with pytest.raises(ValueError):
        create_app(tmp_path, desktop_token="short")


def test_desktop_login_does_not_exist_in_the_web_version(signed_in):
    assert signed_in.get("/desktop-login?token=x", follow_redirects=False).status_code == 404
    assert signed_in.get("/api/app-info").json() == {"desktop": False}


def test_desktop_server_listens_only_on_this_computer(tmp_path):
    import httpx
    from bja_mosaic.desktop import start_server

    token = "d" * 40
    server, port = start_server(tmp_path, token)
    try:
        assert server.servers[0].sockets[0].getsockname()[0] == "127.0.0.1"
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", follow_redirects=True, trust_env=False) as c:
            assert c.get(f"/desktop-login?token={token}").status_code == 200
            assert c.get("/api/projects", headers=H).json() == []
    finally:
        server.should_exit = True
