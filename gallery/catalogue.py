"""Import a bounded sample from the Art Institute's public data export."""

import bz2
from collections import defaultdict
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
import re
import tarfile
import time
from urllib.request import Request, urlopen
from uuid import UUID

ARCHIVE = "https://artic-api-data.s3.amazonaws.com/artic-api-data.tar.bz2"
ARTWORK = re.compile(r"(?:^|/)artworks/([1-9][0-9]*)\.json$")
ARTISTS = frozenset({
    "Katsushika Hokusai", "Utagawa Hiroshige", "Claude Monet",
    "Camille Pissarro", "Gustave Caillebotte", "Vincent van Gogh",
    "Mary Cassatt", "Edgar Degas",
})
REQUIRED = frozenset({24645, 16568, 20684})
PER_ARTIST = 32
MIB = 1024 * 1024


class ImportProblem(Exception):
    """An import failure with a message safe to show to the presenter."""


class BoundedReader:
    def __init__(self, source, limit, deadline):
        self.source = source
        self.limit = limit
        self.deadline = deadline
        self.count = 0

    def read(self, size=-1):
        if time.monotonic() >= self.deadline:
            raise ImportProblem("The catalogue took too long to import. Try again.")
        remaining = self.limit - self.count
        chunk = self.source.read(remaining + 1 if size < 0 else min(size, remaining + 1))
        self.count += len(chunk)
        if self.count > self.limit:
            raise ImportProblem("The catalogue export exceeded its size limit.")
        return chunk


class Description(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1
        elif tag in {"br", "p", "div", "li"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self.hidden:
            self.hidden -= 1
        elif tag in {"p", "div", "li"}:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def clean(value, maximum):
    return " ".join(value.split())[:maximum] if isinstance(value, str) else ""


def normalize(raw, object_id):
    if not isinstance(raw, dict):
        return None
    artist = raw.get("artist_title")
    if not isinstance(artist, str) or artist not in ARTISTS:
        return None
    if raw.get("is_public_domain") is not True:
        return None
    kind = raw.get("artwork_type_title")
    if kind not in ("Painting", "Print"):
        return None
    try:
        image_id = str(UUID(str(raw.get("image_id"))))
    except ValueError:
        return None

    markup = raw.get("description")
    title = clean(raw.get("title"), 300)
    if not title or not isinstance(markup, str):
        return None
    parser = Description()
    parser.feed(markup)
    parser.close()
    description = clean("".join(parser.parts), 1600)
    if len(description) < 30:
        return None

    return {
        "id": object_id,
        "title": title,
        "artist": artist,
        "kind": kind,
        "date": clean(raw.get("date_display"), 120),
        "place": clean(raw.get("place_of_origin"), 100),
        "medium": clean(raw.get("medium_display"), 230),
        "description": description,
        "image_id": image_id,
    }


def select_records(archive, progress):
    """Select the lowest museum IDs for each artist and always keep the anchors."""
    pools = defaultdict(dict)
    anchors = {}
    for scanned, entry in enumerate(archive, 1):
        if scanned > 450_000:
            raise ImportProblem("The museum export has more entries than this demo supports.")
        if scanned % 2000 == 0:
            progress(scanned, sum(map(len, pools.values())) + len(anchors))
        match = ARTWORK.search(entry.name)
        if not match or not entry.isfile() or entry.size > 256 * 1024:
            continue
        object_id = int(match[1])
        try:
            with archive.extractfile(entry) as source:
                item = normalize(json.load(source), object_id)
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if item is None:
            continue
        if object_id in REQUIRED:
            anchors[object_id] = item
            continue
        pool = pools[item["artist"]]
        pool[object_id] = item
        if len(pool) > PER_ARTIST:
            del pool[max(pool)]
    if missing := REQUIRED.difference(anchors):
        raise ImportProblem(f"The export is missing required public artwork records {', '.join(map(str, sorted(missing)))}.")
    records = [*anchors.values(), *(item for pool in pools.values() for item in pool.values())]
    progress(scanned, len(records))
    return sorted(records, key=lambda record: record["id"])


def fetch_catalogue(update):
    deadline = time.monotonic() + 180
    request = Request(ARCHIVE, headers={"User-Agent": "gallery-index-rag/0.1.0 (AdventureWave Labs)"})
    with urlopen(request, timeout=15) as response:
        compressed = BoundedReader(response, 220 * MIB, deadline)
        length = response.headers.get("Content-Length", "")
        total = int(length) if length.isascii() and length.isdecimal() else None
        if total and total > compressed.limit:
            raise ImportProblem("The compressed museum export is larger than this demo supports.")
        update(total_bytes=total)

        def progress(scanned, selected):
            update(bytes=compressed.count, scanned=scanned, selected=selected)

        with bz2.BZ2File(compressed) as decompressor:
            raw = BoundedReader(decompressor, 8 * 1024 * MIB, deadline)
            with tarfile.open(fileobj=raw, mode="r|", bufsize=1024 * 1024) as archive:
                records = select_records(archive, progress)
            while raw.read(MIB):
                pass

        update(bytes=compressed.count, selected=len(records))
        return records, {
            "source_modified": response.headers.get("Last-Modified"),
            "imported_at": datetime.now(timezone.utc).isoformat(),
        }


def passage(artwork):
    fields = (artwork["title"], artwork["artist"], artwork["kind"], artwork["date"],
              artwork["place"], artwork["medium"], artwork["description"])
    return ". ".join(filter(None, fields))
