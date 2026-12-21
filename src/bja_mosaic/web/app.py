"""The FastAPI application."""

from __future__ import annotations

import io
import secrets
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from ..chart import Chart
from ..instructions import build_pattern
from ..photo import (
    ANCHORS, PhotoOptions, TextOverlay, contrast_ratio, load_rgb, make_crochetable, photo_to_chart,
    suggest_colors,
)
from ..settings import PatternSettings, Technique
from .models import HEX_RE, BlankProject, FixRequest, Project, ProjectSettings, ProjectUpdate
from .security import (
    SECURITY_HEADERS, SESSION_COOKIE, LoginLimiter, Sessions, code_matches, load_or_create_code,
)
from .store import NotFound, ProjectStore

STATIC = Path(__file__).parent / "static"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
SESSION_SECONDS = 30 * 24 * 3600
PUBLIC_PATHS = {"/login", "/static/style.css", "/static/logo.png", "/static/login.jpg"}
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

LOGIN_PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tidy Mosaics: sign in</title>
<link rel="icon" href="/static/logo.png">
<link rel="stylesheet" href="/static/style.css"></head>
<body class="login"><div class="login-hero">
<img class="login-art" src="/static/login.jpg" alt="">
<main class="card">
<h1><img class="brand-mark" src="/static/logo.png" alt=""> Tidy Mosaics</h1>
<p>Enter the access code shown on the computer running the app.</p>
{error}
<form method="post" action="/login">
<label for="code">Access code</label>
<input id="code" name="code" autocomplete="current-password" autocapitalize="none" spellcheck="false" required autofocus>
<button type="submit">Sign in</button>
</form></main></div></body></html>"""


def photo_options(
    width: Annotated[int, Form(ge=4, le=400)],
    rows: Annotated[int | None, Form(ge=4, le=600)] = None,
    gauge_stitches: Annotated[float | None, Form(gt=0, le=100)] = None,
    gauge_rows: Annotated[float | None, Form(gt=0, le=100)] = None,
    threshold: Annotated[int | None, Form(ge=0, le=255)] = None,
    light: Annotated[str, Form(pattern="^(A|B|auto)$")] = "auto",
    technique: Annotated[Technique, Form()] = Technique.STANDARD,
    style: Annotated[str, Form(pattern="^(detailed|silhouette)$")] = "detailed",
    detail: Annotated[int, Form(ge=1, le=5)] = 4,
    plain_background: Annotated[bool, Form()] = False,
    text: Annotated[str | None, Form(max_length=200)] = None,
    text_height: Annotated[int, Form(ge=7, le=140)] = 14,
    text_position: Annotated[str, Form()] = "bottom",
    text_color: Annotated[str, Form(pattern="^(A|B|auto)$")] = "auto",
    text_box: Annotated[int, Form(ge=0, le=10)] = 0,
    text_placement: Annotated[str, Form(pattern="^(band|overlay)$")] = "band",
) -> PhotoOptions:
    if text_position not in ANCHORS:
        raise HTTPException(422, "Unknown text position.")
    gauge = (gauge_stitches, gauge_rows) if gauge_stitches and gauge_rows else None
    texts = ()
    if text and text.strip():
        texts = (TextOverlay(text.strip().replace("\\n", "\n"), height_rows=text_height,
                             position=text_position, color=text_color, box=text_box,
                             placement=text_placement),)
    try:
        return PhotoOptions(width=width, rows=rows, gauge=gauge, threshold=threshold,
                            light_color=light, technique=technique, texts=texts,
                            style=style, detail=detail, plain_background=plain_background)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None

def convert(data: bytes, opts: PhotoOptions):
    try:
        return photo_to_chart(io.BytesIO(data), opts)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    except OSError:
        raise HTTPException(400, "That file couldn't be read as a picture. Try a JPEG or PNG.") from None


def pattern_settings(s: ProjectSettings) -> PatternSettings:
    return PatternSettings(
        technique=s.technique, row_method=s.row_method, row_start=s.row_start, foundation=s.foundation,
        finishing=s.finishing, edge_stitches=s.edge_stitches, left_handed=s.left_handed,
        color_names=s.color_names,
    )


def create_app(data_dir: Path, access_code: str | None = None, desktop_token: str | None = None) -> FastAPI:
    """Build the app.

    desktop_token: set by the Mac app. The app's own window signs in by opening
    /desktop-login with this one-time-per-launch secret; there is no access code to type
    and no "Sign out". The server must then only listen on 127.0.0.1.
    """
    data_dir = Path(data_dir)
    if desktop_token is not None and len(desktop_token) < 32:
        raise ValueError("desktop_token must be a long random secret")
    code = access_code or desktop_token or load_or_create_code(data_dir)
    public_paths = PUBLIC_PATHS | ({"/desktop-login"} if desktop_token else set())
    store = ProjectStore(data_dir)
    sessions = Sessions(SESSION_SECONDS)
    limiter = LoginLimiter()

    app = FastAPI(title="Tidy Mosaics", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.access_code = code

    # ----- middleware: headers, size limit, same-origin checks, sign-in --------------

    @app.middleware("http")
    async def guard(request: Request, call_next):
        response = await _guard(request, call_next)
        for k, v in SECURITY_HEADERS.items():
            response.headers.setdefault(k, v)
        return response

    async def _guard(request: Request, call_next):
        length = request.headers.get("content-length")
        if length and (not length.isdigit() or int(length) > MAX_UPLOAD_BYTES + 64 * 1024):
            return JSONResponse({"detail": "That upload is too large (20 MB limit)."}, 413)

        if request.method in UNSAFE_METHODS:
            origin = request.headers.get("origin")
            host = request.headers.get("host", "")
            if origin and origin.split("://", 1)[-1] != host:
                return JSONResponse({"detail": "Cross-site request refused."}, 403)
            if request.url.path.startswith("/api/") and request.headers.get("x-mosaic") != "1":
                return JSONResponse({"detail": "Missing request header."}, 403)

        path = request.url.path
        if path not in public_paths and not sessions.valid(request.cookies.get(SESSION_COOKIE)):
            if path.startswith("/api/"):
                return JSONResponse({"detail": "Please sign in."}, 401)
            return RedirectResponse("/login", 303)
        return await call_next(request)

    # ----- sign in / out ---------------------------------------------------------------------

    @app.get("/login", response_class=HTMLResponse)
    def login_page(e: str | None = None):
        messages = {
            "1": '<p class="error">That code didn\'t match. Please try again.</p>',
            "2": '<p class="error">Too many tries. Please wait 15 minutes.</p>',
        }
        return LOGIN_PAGE.format(error=messages.get(e or "", ""))

    @app.post("/login")
    def login(request: Request, code_given: Annotated[str, Form(alias="code", max_length=100)]):
        client = request.client.host if request.client else "unknown"
        if limiter.blocked(client):
            return RedirectResponse("/login?e=2", 303)
        if not code_matches(code_given, code):
            limiter.fail(client)
            return RedirectResponse("/login?e=1", 303)
        limiter.reset(client)
        return start_session(request)

    def start_session(request: Request) -> RedirectResponse:
        resp = RedirectResponse("/", 303)
        resp.set_cookie(
            SESSION_COOKIE, sessions.create(), max_age=SESSION_SECONDS,
            httponly=True, samesite="strict", secure=request.url.scheme == "https", path="/",
        )
        return resp

    if desktop_token:
        @app.get("/desktop-login")
        def desktop_login(request: Request, token: str = ""):
            if not secrets.compare_digest(token.encode(), desktop_token.encode()):
                return HTMLResponse("Please open Tidy Mosaics from its app icon.", 403)
            return start_session(request)

    @app.get("/api/app-info")
    def app_info():
        return {"desktop": bool(desktop_token)}

    @app.post("/logout")
    def logout(request: Request):
        sessions.end(request.cookies.get(SESSION_COOKIE))
        resp = RedirectResponse("/login", 303)
        resp.delete_cookie(SESSION_COOKIE, path="/")
        return resp

    # ----- pages -------------------------------------------------------------------------------

    for page in ("index", "editor", "follow", "print"):
        route = "/" if page == "index" else f"/{page}"

        def serve(_p: str = page) -> FileResponse:
            return FileResponse(STATIC / f"{_p}.html", media_type="text/html")

        app.get(route, include_in_schema=False)(serve)

    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    # ----- projects API ---------------------------------------------------------------------------

    def _get(project_id: str) -> Project:
        try:
            return store.get(project_id)
        except NotFound:
            raise HTTPException(404, "Project not found.") from None

    @app.get("/api/projects")
    def list_projects():
        return [
            {"id": p.id, "name": p.name, "width": len(p.chart[0]), "rows": len(p.chart),
             "current_row": p.current_row, "updated": p.updated, "technique": p.settings.technique,
             "color_hex": p.settings.color_hex, "color_names": p.settings.color_names}
            for p in store.list()
        ]

    @app.post("/api/projects/blank")
    def new_blank(body: BlankProject):
        chart = Chart.from_rows([[r % 2] * body.width for r in range(body.rows)])
        now = store.now()
        p = Project(id=store.new_id(), name=body.name, chart=chart.to_strings(), created=now, updated=now)
        return store.save(p)

    def _read_upload(photo: UploadFile) -> bytes:
        data = photo.file.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "That photo is too large (20 MB limit).")
        return data

    @app.post("/api/photo/colors")
    def photo_colors(
        photo: Annotated[UploadFile, File()],
        threshold: Annotated[int | None, Form(ge=0, le=255)] = None,
        light: Annotated[str, Form(pattern="^(A|B|auto)$")] = "auto",
    ):
        """Suggest the two yarn colors for a photo. Nothing is stored."""
        data = _read_upload(photo)
        try:
            s = suggest_colors(load_rgb(io.BytesIO(data)), threshold)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        except OSError:
            raise HTTPException(400, "That file couldn't be read as a picture. Try a JPEG or PNG.") from None
        light_hex, dark_hex = (s.background, s.design) if s.light_is_background else (s.design, s.background)
        if light == "A":
            a_hex, b_hex = light_hex, dark_hex
        elif light == "B":
            a_hex, b_hex = dark_hex, light_hex
        else:
            a_hex, b_hex = s.background, s.design
        return {"color_a": a_hex, "color_b": b_hex, "contrast": contrast_ratio(a_hex, b_hex)}

    @app.post("/api/photo/preview")
    def photo_preview(
        photo: Annotated[UploadFile, File()],
        opts: Annotated[PhotoOptions, Depends(photo_options)],
    ):
        """Convert a photo to a chart without saving anything, so the options can be tried out."""
        result = convert(_read_upload(photo), opts)
        a_hex, b_hex = result.colors
        return {"chart": result.chart.to_strings(), "color_a": a_hex, "color_b": b_hex,
                "contrast": contrast_ratio(a_hex, b_hex)}

    @app.post("/api/projects/from-photo")
    def new_from_photo(
        photo: Annotated[UploadFile, File()],
        name: Annotated[str, Form(min_length=1, max_length=80)],
        opts: Annotated[PhotoOptions, Depends(photo_options)],
        color_a: Annotated[str | None, Form(pattern=HEX_RE.pattern)] = None,
        color_b: Annotated[str | None, Form(pattern=HEX_RE.pattern)] = None,
    ):
        result = convert(_read_upload(photo), opts)
        technique = opts.technique
        now = store.now()
        yarns = (color_a, color_b) if color_a and color_b else result.colors
        p = Project(id=store.new_id(), name=name, chart=result.chart.to_strings(),
                    settings=ProjectSettings(technique=technique, color_hex=yarns), created=now, updated=now)
        store.save(p)
        return {"project": p, "changed": result.changed, "before": result.target.to_strings(),
                "threshold": result.threshold, "suggested_colors": result.colors}

    @app.get("/api/projects/{project_id}")
    def get_project(project_id: str):
        return _get(project_id)

    @app.put("/api/projects/{project_id}")
    def update_project(project_id: str, body: ProjectUpdate):
        p = _get(project_id)
        changes = body.model_dump(exclude_none=True)
        if "settings" in changes:
            changes["settings"] = body.settings
        updated = p.model_copy(update={**changes, "updated": store.now()})
        updated = Project.model_validate(updated.model_dump())  # re-check limits
        return store.save(updated)

    @app.delete("/api/projects/{project_id}")
    def delete_project(project_id: str):
        try:
            store.delete(project_id)
        except NotFound:
            raise HTTPException(404, "Project not found.") from None
        return Response(status_code=204)

    @app.post("/api/projects/{project_id}/fix")
    def fix_project(project_id: str, body: FixRequest | None = None):
        import numpy as np

        p = _get(project_id)
        chart = Chart.from_strings(p.chart)
        before = np.array(chart.cells)
        weights = np.ones(before.shape)
        # Squares the person just drew are kept if at all possible; neighbors give way instead.
        for row, col in (body.locked if body else []):
            if 1 <= row <= chart.height and 1 <= col <= chart.width:
                weights[row - 1, col - 1] = 50.0
        fixed = make_crochetable(before, weights, technique=p.settings.technique)
        changed = sorted((int(r) + 1, int(c) + 1) for r, c in np.argwhere(fixed != before))
        p = p.model_copy(update={"chart": Chart.from_rows(fixed.tolist()).to_strings(), "updated": store.now()})
        store.save(p)
        return {"project": p, "changed": changed}

    @app.get("/api/projects/{project_id}/pattern")
    def get_pattern(project_id: str):
        p = _get(project_id)
        chart = Chart.from_strings(p.chart)
        settings = pattern_settings(p.settings)
        pat = build_pattern(chart, settings)
        return {
            "ok": pat.ok,
            "problems": [{"row": x.row, "column": x.column, "rule": x.rule, "message": x.message}
                         for x in pat.problems],
            "rows": [{"number": r.number, "color": r.color, "text": r.text, "plain": r.plain,
                      "stitches": list(r.stitches), "stitch_count": r.stitch_count,
                      "steps": [{"kind": st.kind, "count": st.count, "label": st.label, "plain": st.plain}
                                for st in r.steps]} for r in pat.rows],
            "notes": list(pat.notes),
            "abbreviations": pat.abbreviations,
            "stitch_guide": pat.stitch_guide,
            "finishing": pat.finishing,
            "front": chart.with_edges(settings.edge_stitches).to_strings(),
            "back": (chart.back_view().with_edges(settings.edge_stitches).to_strings()
                     if settings.technique is Technique.REVERSIBLE else None),
            "tails": pat.tails,
        }

    return app
