"""Persist and atomically replace small Qdrant catalogue snapshots."""

import fcntl
import json
import logging
from pathlib import Path
import re
import shutil
import threading
import time
from uuid import uuid4

from qdrant_client import QdrantClient, models

from .catalogue import ImportProblem, fetch_catalogue, passage

MODEL = "BAAI/bge-small-en-v1.5"
DIMENSIONS = 384
COLLECTION = "artworks"
SCHEMA = 1
MIN_SCORE = 0.53
BATCH = 16
LOG = logging.getLogger("gallery.index")


class Embeddings:
    def __init__(self, cache):
        self.cache = cache
        self.model = None
        self.lock = threading.Lock()

    def get_model(self):
        with self.lock:
            if self.model is None:
                from fastembed import TextEmbedding
                self.model = TextEmbedding(MODEL, cache_dir=str(self.cache), threads=2)
            return self.model

    def documents(self, passages):
        return self.get_model().passage_embed(passages, batch_size=BATCH)

    def question(self, question):
        return next(self.get_model().query_embed(question)).tolist()


class CatalogueIndex:
    def __init__(self, root, importer=fetch_catalogue, embeddings=None):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.guard = (self.root / "process.lock").open("a")
        try:
            fcntl.flock(self.guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.guard.close()
            raise RuntimeError("gallery-index-rag is already running with this data directory.") from None

        self.importer = importer
        self.embeddings = embeddings or Embeddings(self.root / "models")
        self.lock = threading.Lock()
        self.worker = None
        self.current = None
        self.database = None
        self.started = None
        self.progress = {"state": "empty"}
        self.reopen()

    def connect(self, name):
        return QdrantClient(path=str(self.root / name), force_disable_check_same_thread=True)

    def reopen(self):
        pointer = self.root / "active.json"
        if not pointer.exists():
            return
        database = None
        try:
            metadata = json.loads(pointer.read_text(encoding="utf-8"))
            name = metadata["snapshot"]
            if metadata["schema"] != SCHEMA or not re.fullmatch(r"index-[0-9a-f]{32}", name):
                raise ValueError
            if metadata["model"] != MODEL or not (self.root / name).is_dir():
                raise ValueError
            database = self.connect(name)
            if database.count(COLLECTION, exact=True).count != metadata["count"] or not metadata["count"]:
                raise ValueError
            self.database = database
            self.current = metadata
            self.progress = {
                "state": "ready", "bytes": metadata["bytes"], "scanned": metadata["scanned"],
                "selected": metadata["count"], "embedded": metadata["count"],
                "duration_ms": metadata["duration_ms"],
            }
        except Exception as error:
            if database is not None:
                database.close()
            LOG.warning("Stored catalogue could not be opened (%s)", type(error).__name__)
            self.progress = {"state": "failed", "error": "The saved index could not be opened. Build it again."}

    def status(self):
        with self.lock:
            return {
                **self.progress,
                "index": self.current,
                "elapsed_ms": self.progress.get("duration_ms", 0) if self.started is None
                else round((time.monotonic() - self.started) * 1000),
            }

    def update(self, **changes):
        with self.lock:
            self.progress.update(changes)

    def start(self):
        with self.lock:
            if self.worker is not None and self.worker.is_alive():
                return False
            self.progress = {"state": "fetch", "bytes": 0, "scanned": 0, "selected": 0, "embedded": 0}
            self.started = time.monotonic()
            self.worker = threading.Thread(target=self.build, daemon=True)
            self.worker.start()
            return True

    def finish(self, **changes):
        self.progress.update(changes)
        self.progress["duration_ms"] = round((time.monotonic() - self.started) * 1000)
        self.started = None

    def build(self):
        candidate = None
        pointer = self.root / "active.next.json"
        name = f"index-{uuid4().hex}"
        published = False
        try:
            records, provenance = self.importer(self.update)
            if not records:
                raise ImportProblem("The museum export contained no eligible records.")
            self.update(state="vectorize", selected=len(records))
            candidate = self.connect(name)
            candidate.create_collection(COLLECTION, vectors_config=models.VectorParams(
                size=DIMENSIONS, distance=models.Distance.COSINE,
            ))
            for offset in range(0, len(records), BATCH):
                batch = records[offset:offset + BATCH]
                vectors = self.embeddings.documents([passage(record) for record in batch])
                points = [
                    models.PointStruct(id=record["id"], vector=list(map(float, vec)), payload=record)
                    for record, vec in zip(batch, vectors, strict=True)
                ]
                candidate.upsert(COLLECTION, points, wait=True)
                self.update(embedded=offset + len(points))

            self.update(state="open")
            if candidate.count(COLLECTION, exact=True).count != len(records):
                raise ImportProblem("The vector index did not contain every selected record.")
            with self.lock:
                previous, previous_metadata = self.database, self.current
                metadata = {
                    **provenance, "schema": SCHEMA, "snapshot": name, "model": MODEL,
                    "count": len(records), "dimensions": DIMENSIONS,
                    "bytes": self.progress["bytes"], "scanned": self.progress["scanned"],
                    "duration_ms": round((time.monotonic() - self.started) * 1000),
                }
                pointer.write_text(json.dumps(metadata), encoding="utf-8")
                pointer.replace(self.root / "active.json")
                self.database, self.current = candidate, metadata
                published = True
                self.finish(state="ready")

            if previous is not None:
                try:
                    previous.close()
                    shutil.rmtree(self.root / previous_metadata["snapshot"])
                except Exception as error:
                    LOG.warning("Previous snapshot cleanup failed (%s)", type(error).__name__)
        except Exception as error:
            message = str(error) if isinstance(error, ImportProblem) else (
                "The import could not finish. Check internet access and available disk space, then try again."
            )
            LOG.warning("Catalogue build failed (%s)", type(error).__name__)
            with self.lock:
                self.finish(state="failed", error=message)
        finally:
            if not published:
                if candidate is not None:
                    candidate.close()
                shutil.rmtree(self.root / name, ignore_errors=True)
                pointer.unlink(missing_ok=True)

    def search(self, question, *, min_score=MIN_SCORE):
        with self.lock:
            if self.database is None:
                return None
        query = self.embeddings.question(question)
        with self.lock:
            hits = self.database.query_points(
                COLLECTION, query=query, limit=5, score_threshold=min_score, with_payload=True,
            ).points
            snapshot = self.current["snapshot"]
        return snapshot, [dict(hit.payload, score=round(hit.score, 4)) for hit in hits]

    def close(self):
        if self.worker is not None:
            self.worker.join()
        if self.database is not None:
            self.database.close()
        self.guard.close()
