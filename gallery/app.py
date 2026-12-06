"""Same-origin demo API and browser interface."""

from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path
import threading

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .catalogue import ARCHIVE
from .generation import DEFAULT_MODEL, GenerationProblem, OpenRouter
from .index import CatalogueIndex, DIMENSIONS, MODEL

STATIC = Path(__file__).parent / "static"
LOG = logging.getLogger("gallery.app")


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    generate: bool = True


def create_app(root=None, index_factory=CatalogueIndex, generator=None):
    data_dir = root if root is not None else os.getenv("GALLERY_DATA_DIR", ".gallery")
    model = os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL)
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    provider = generator if generator is not None else (OpenRouter(key, model) if key else None)
    generation_slots = threading.BoundedSemaphore(2)

    @asynccontextmanager
    async def lifespan(app):
        index = index_factory(data_dir)
        app.state.index = index
        try:
            yield
        finally:
            index.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    hosts = ["localhost", "127.0.0.1"]
    if os.getenv("CODESPACES") == "true":
        codespace = os.getenv("CODESPACE_NAME")
        domain = os.getenv("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
        hosts.append(f"{codespace}-8080.{domain}" if codespace else f"*.{domain}")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts, www_redirect=False)

    @app.middleware("http")
    async def protect_browser(request: Request, call_next):
        if request.method == "POST" and request.url.path.startswith("/api/"):
            media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
            if media_type != "application/json" or request.headers.get("sec-fetch-site") == "cross-site":
                return Response(status_code=415)
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; "
            "img-src 'self' https://www.artic.edu; connect-src 'self'; "
            "base-uri 'none'; form-action 'self'; frame-ancestors 'self'"
        )
        return response

    @app.get("/api/status")
    def status(request: Request):
        return {
            **request.app.state.index.status(), "archive": ARCHIVE,
            "embedding_model": MODEL, "dimensions": DIMENSIONS,
            "generation": {"configured": provider is not None, "model": provider.model if provider else None},
        }

    @app.post("/api/import", status_code=202)
    def start(request: Request):
        if not request.app.state.index.start():
            raise HTTPException(409, "An import is already running.")
        return {"started": True}

    @app.post("/api/ask")
    def ask(body: Question, request: Request):
        question = body.question.strip()
        if not question:
            raise HTTPException(422, "Enter a question about an artwork or artist.")
        try:
            results = request.app.state.index.search(question)
        except Exception as error:
            LOG.warning("Vector search failed (%s)", type(error).__name__)
            raise HTTPException(503, "Vector search could not run. Try again shortly.") from None
        if results is None:
            raise HTTPException(409, "Build the index before asking a question.")
        snapshot, sources = results
        result = {"snapshot": snapshot, "question": question, "sources": sources, "paragraphs": []}
        if not sources:
            return dict(result, mode="no_matches")
        if provider is None or not body.generate:
            return dict(result, mode="retrieval")
        if not generation_slots.acquire(blocking=False):
            return dict(result, mode="provider_error", message="OpenRouter is busy. Try again shortly.")
        try:
            paragraphs = provider.answer(question, sources)
            return dict(result, mode="answered" if paragraphs else "insufficient", paragraphs=paragraphs)
        except GenerationProblem as error:
            return dict(result, mode="provider_error", message=str(error))
        finally:
            generation_slots.release()

    app.mount("/", StaticFiles(directory=STATIC, html=True), name="gallery")
    return app
