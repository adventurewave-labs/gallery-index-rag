"""Serve the public catalogue and its read-only search endpoint."""

from contextlib import asynccontextmanager
import os
from pathlib import Path
from threading import BoundedSemaphore
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints

from .index import CatalogueIndex

PUBLIC_MIN_SCORE = 0.60

class SearchQuery(BaseModel):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=300)]


def create_app():
    @asynccontextmanager
    async def lifespan(app):
        index = CatalogueIndex(os.environ.get("GALLERY_DATA_DIR", ".gallery"))
        app.state.index = index
        if not index.status()["index"]:
            index.start()
        try:
            yield
        finally:
            index.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    hosts = ["localhost", "127.0.0.1", "healthcheck.railway.app"]
    if public_domain := os.environ.get("RAILWAY_PUBLIC_DOMAIN"):
        hosts.append(public_domain)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["https://adventurewave-labs.github.io"],
        allow_methods=["POST"],
        allow_headers=["Content-Type"],
    )
    query_slots = BoundedSemaphore(2)

    @app.get("/api/health")
    def health():
        metadata = app.state.index.status()["index"]
        if not metadata:
            raise HTTPException(503, "Catalogue index is warming up.")
        return {"indexed": metadata["count"]}

    @app.post("/api/search")
    def search(body: SearchQuery):
        if not query_slots.acquire(blocking=False):
            raise HTTPException(429, "Search is busy. Try again shortly.")
        try:
            index = app.state.index
            result = index.search(body.query, min_score=PUBLIC_MIN_SCORE)
            if result is None:
                raise HTTPException(503, "Catalogue index is warming up.")
            _, sources = result
            return {"indexed": index.status()["index"]["count"], "sources": sources}
        finally:
            query_slots.release()

    app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[1] / "docs", html=True))
    return app
