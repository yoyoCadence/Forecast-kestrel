import hashlib
import hmac
import secrets
import time
from datetime import UTC, datetime
from importlib.resources import files
from typing import Literal
from urllib.parse import parse_qs

from fastapi import FastAPI, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, PackageLoader

from .evaluation import evaluate
from .models import Slug

COOKIE = "kestrel_session"
SESSION_AGE = 12 * 60 * 60

templates = Environment(loader=PackageLoader("kestrel"), autoescape=True)


def date_text(value):
    parsed = datetime.fromisoformat(value) if isinstance(value, str) else value
    return parsed.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")


templates.filters["date_text"] = date_text


def signature(value, token):
    return hmac.new(
        token.encode(), ("kestrel-session:" + value).encode(), hashlib.sha256
    ).hexdigest()


def signed_session(token):
    value = f"{int(time.time()) + SESSION_AGE}.{secrets.token_urlsafe(24)}"
    return f"{value}.{signature(value, token)}"


def valid_session(cookie, token):
    try:
        expiry, nonce, proof = cookie.split(".", 2)
        return int(expiry) > time.time() and hmac.compare_digest(
            proof.encode(), signature(f"{expiry}.{nonce}", token).encode()
        )
    except (ValueError, AttributeError):
        return False


def document(template, status=200, **values):
    return HTMLResponse(
        templates.get_template(template).render(**values),
        status_code=status,
        headers={
            "Cache-Control": "no-store",
            "Content-Security-Policy": (
                "default-src 'none'; style-src 'self'; img-src 'self'; "
                "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
            ),
            "Referrer-Policy": "no-referrer",
        },
    )


def mount_dashboard(app: FastAPI, ledger, token):
    app.mount(
        "/dashboard/static",
        StaticFiles(directory=str(files("kestrel").joinpath("static"))),
        name="dashboard-assets",
    )

    def logged_in(request):
        return valid_session(request.cookies.get(COOKIE, ""), token)

    def redirect_login():
        return RedirectResponse("/dashboard/login", status_code=303)

    @app.get("/", include_in_schema=False)
    def home():
        return RedirectResponse("/dashboard", status_code=303)

    @app.get("/dashboard/login", include_in_schema=False)
    def login_form(request: Request):
        if logged_in(request):
            return RedirectResponse("/dashboard", status_code=303)
        return document("login.html")

    @app.post("/dashboard/login", include_in_schema=False)
    async def login(request: Request):
        parts = bytearray()
        async for part in request.stream():
            if len(parts) + len(part) > 4096:
                return document("login.html", 413, error="Token input is too long.")
            parts.extend(part)
        try:
            provided = parse_qs(parts.decode()).get("token", [""])[0]
        except ValueError:
            return document("login.html", 400, error="Invalid form input.")
        if not hmac.compare_digest(provided.encode(), token.encode()):
            return document("login.html", 401, error="The token did not match.")
        response = RedirectResponse("/dashboard", status_code=303)
        response.set_cookie(
            COOKIE,
            signed_session(token),
            max_age=SESSION_AGE,
            secure=request.url.scheme == "https",
            httponly=True,
            samesite="strict",
            path="/dashboard",
        )
        return response

    @app.post("/dashboard/logout", include_in_schema=False)
    def logout():
        response = redirect_login()
        response.delete_cookie(COOKIE, path="/dashboard", httponly=True, samesite="strict")
        return response

    @app.get("/dashboard", include_in_schema=False)
    def dashboard(request: Request, page: int = Query(1, ge=1, le=10000)):
        if not logged_in(request):
            return redirect_login()
        rows = ledger.list_events(31, (page - 1) * 30)
        return document(
            "events.html", rows=rows[:30], page=page, has_next=len(rows) > 30, active="events"
        )

    @app.get("/dashboard/events/{slug}", include_in_schema=False)
    def event_view(request: Request, slug: Slug):
        if not logged_in(request):
            return redirect_login()
        timeline = ledger.timeline(slug)
        return document("event.html", **timeline, active="events")

    @app.get("/dashboard/evaluation", include_in_schema=False)
    def evaluation_view(
        request: Request,
        mode: Literal["live", "replay"] = "live",
        horizon_hours: int = Query(168, ge=1, le=8760),
        window_hours: int = Query(24, ge=1, le=168),
    ):
        if not logged_in(request):
            return redirect_login()
        results = evaluate(ledger, mode, horizon_hours, window_hours)
        return document("evaluation.html", **results, active="evaluation")
