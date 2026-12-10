import hashlib
import hmac
import secrets
import time
from datetime import UTC, datetime, timedelta
from importlib.resources import files
from typing import Literal
from urllib.parse import parse_qs
from uuid import UUID, uuid4

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, PackageLoader
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from .evaluation import evaluate
from .models import Slug
from .research import QuestionRequest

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


async def read_form(request, limit):
    parts = bytearray()
    async for part in request.stream():
        if len(parts) + len(part) > limit:
            raise HTTPException(413, "Form input is too long")
        parts.extend(part)
    try:
        return {key: values[0] for key, values in parse_qs(parts.decode()).items()}
    except ValueError as error:
        raise HTTPException(400, "Invalid form input") from error


def mount_dashboard(app: FastAPI, ledger, token, questions, settlements, experiments):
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
        try:
            form = await read_form(request, 4096)
        except HTTPException as error:
            return document("login.html", error.status_code, error=error.detail)
        provided = form.get("token", "")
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

    def form_token(request):
        return signature("question-form:" + request.cookies.get(COOKIE, ""), token)

    async def question_form(request):
        form = await read_form(request, 8192)
        if not hmac.compare_digest(form_token(request).encode(), form.get("csrf", "").encode()):
            raise HTTPException(403, "Question form expired. Reload it and try again.")
        return form

    @app.get("/dashboard/questions/new", include_in_schema=False)
    def new_question(request: Request):
        if not logged_in(request):
            return redirect_login()
        return document(
            "question_form.html", active="events", csrf=form_token(request), job_id=uuid4()
        )

    @app.post("/dashboard/questions", include_in_schema=False)
    async def submit_question(request: Request, background: BackgroundTasks):
        if not logged_in(request):
            return redirect_login()
        form = await question_form(request)
        try:
            job_id = UUID(form.get("job_id", ""))
            spec = QuestionRequest(question=form.get("question", ""))
        except (ValidationError, ValueError):
            return document(
                "question_form.html",
                422,
                active="events",
                csrf=form_token(request),
                job_id=uuid4(),
                question=form.get("question", ""),
                error="Enter a question between 1 and 600 characters.",
            )
        await run_in_threadpool(questions.register, job_id, spec)
        background.add_task(questions.background, job_id)
        return RedirectResponse(f"/dashboard/questions/{job_id}", status_code=303)

    @app.get("/dashboard/questions/{job_id}", include_in_schema=False)
    def question_progress(request: Request, job_id: UUID):
        if not logged_in(request):
            return redirect_login()
        job = questions.read(job_id)
        newest_attempt = job["last_attempt_at"] or job["created_at"]
        retry = job["status"] == "retryable_error" or (
            not job["finished_at"] and datetime.now(UTC) - newest_attempt >= timedelta(minutes=6)
        )
        return document(
            "question_progress.html",
            active="events",
            csrf=form_token(request),
            refresh=not job["finished_at"] and not retry,
            retry=retry,
            job=job,
        )

    @app.post("/dashboard/questions/{job_id}/resume", include_in_schema=False)
    async def resume_question(request: Request, job_id: UUID, background: BackgroundTasks):
        if not logged_in(request):
            return redirect_login()
        await question_form(request)
        job = await run_in_threadpool(questions.read, job_id)
        if not job["finished_at"]:
            background.add_task(questions.background, job_id)
        return RedirectResponse(f"/dashboard/questions/{job_id}", status_code=303)

    @app.get("/dashboard/events/{slug}", include_in_schema=False)
    def event_view(request: Request, slug: Slug):
        if not logged_in(request):
            return redirect_login()
        timeline = ledger.timeline(slug)
        return document("event.html", **timeline, active="events")

    @app.get("/dashboard/experiments", include_in_schema=False)
    def experiment_list(request: Request, page: int = Query(1, ge=1, le=10000)):
        if not logged_in(request):
            return redirect_login()
        rows = experiments.list(31, (page - 1) * 30)
        return document(
            "experiments.html",
            rows=rows[:30],
            page=page,
            has_next=len(rows) > 30,
            active="experiments",
        )

    @app.get("/dashboard/experiments/{trial}", include_in_schema=False)
    def experiment_detail(request: Request, trial: Slug):
        if not logged_in(request):
            return redirect_login()
        return document(
            "experiment.html", trial=trial, active="experiments", **experiments.report(trial)
        )

    @app.get("/dashboard/resolutions", include_in_schema=False)
    def resolution_queue(
        request: Request, page: int = Query(1, ge=1, le=10000), markets_only: bool = False
    ):
        if not logged_in(request):
            return redirect_login()
        rows = settlements.list(31, (page - 1) * 30, markets_only=markets_only)
        return document(
            "resolutions.html",
            rows=rows[:30],
            page=page,
            has_next=len(rows) > 30,
            markets_only=markets_only,
            active="resolutions",
        )

    @app.get("/dashboard/evaluation", include_in_schema=False)
    def evaluation_view(
        request: Request,
        mode: Literal["live", "replay"] = "live",
        horizon_hours: int = Query(168, ge=1, le=175200),
        window_hours: int = Query(24, ge=1, le=8760),
    ):
        if not logged_in(request):
            return redirect_login()
        results = evaluate(ledger, mode, horizon_hours, window_hours)
        return document("evaluation.html", **results, active="evaluation")
