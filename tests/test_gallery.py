import io
import json
from pathlib import Path
import tarfile
import tempfile
import threading
import time
import unittest
from urllib.error import HTTPError

from fastapi.testclient import TestClient

from gallery.app import create_app
from gallery.catalogue import BoundedReader, ImportProblem, PER_ARTIST, normalize, select_records
from gallery.generation import ENDPOINT, GenerationProblem, OpenRouter
from gallery.index import CatalogueIndex

from tests.fixtures import ART, EXAMPLE_KEY, FixtureEmbeddings, completion, fixture_import


def wait(index):
    index.worker.join(10)
    if index.worker.is_alive():
        raise AssertionError("The test index did not finish.")


class IndexTests(unittest.TestCase):
    def test_restart_and_failed_rebuild_preserve_snapshot(self):
        with tempfile.TemporaryDirectory() as root:
            first = CatalogueIndex(root, fixture_import, FixtureEmbeddings())
            self.assertTrue(first.start())
            wait(first)
            original = first.status()["index"]
            self.assertEqual(first.search("Water Lilies")[1][0]["id"], ART["id"])
            first.close()

            def failure(update):
                raise ImportProblem("Fixture import failed.")

            second = CatalogueIndex(root, failure, FixtureEmbeddings())
            try:
                self.assertEqual(second.status()["index"], original)
                with self.assertLogs("gallery.index", level="WARNING"):
                    self.assertTrue(second.start())
                    wait(second)
                self.assertEqual(second.status()["state"], "failed")
                self.assertEqual(second.search("Water Lilies")[0], original["snapshot"])
                self.assertEqual(second.search("quasar")[1], [])
            finally:
                second.close()

    def test_concurrent_rebuild_conflicts(self):
        proceed = threading.Event()

        def slow(update):
            if not proceed.wait(5):
                raise AssertionError("Test failed to release the import.")
            return fixture_import(update)

        with tempfile.TemporaryDirectory() as root:
            app = create_app(root, lambda folder: CatalogueIndex(folder, slow, FixtureEmbeddings()))
            with TestClient(app, base_url="http://127.0.0.1") as client:
                try:
                    self.assertEqual(client.post("/api/import", json={}).status_code, 202)
                    self.assertEqual(client.post("/api/import", json={}).status_code, 409)
                    self.assertEqual(client.post("/api/ask", json={"question": "Water Lilies"}).status_code, 409)
                    self.assertEqual(client.post("/api/import", content="x").status_code, 415)
                    self.assertEqual(client.post("/api/import", json={}, headers={"Sec-Fetch-Site": "cross-site"}).status_code, 415)
                    self.assertEqual(client.get("/api/status", headers={"Host": "rebound.example"}).status_code, 400)
                finally:
                    proceed.set()
                wait(app.state.index)
                self.assertEqual(client.get("/api/status").json()["state"], "ready")


class CatalogueTests(unittest.TestCase):
    def test_selection_keeps_lowest_eligible_ids_and_all_anchors(self):
        sample = io.BytesIO()
        anchors = {16568: "Claude Monet", 20684: "Gustave Caillebotte", 24645: "Katsushika Hokusai"}
        entries = [(i, "Claude Monet") for i in range(PER_ARTIST + 10, 0, -1)] + list(anchors.items())
        with tarfile.open(fileobj=sample, mode="w") as archive:
            for object_id, artist in [(700, None), *entries]:
                body = b"malformed JSON" if artist is None else json.dumps({
                    "title": f"Artwork {object_id}", "artist_title": artist, "artwork_type_title": "Painting",
                    "is_public_domain": True, "image_id": ART["image_id"], "description": ART["description"],
                }).encode()
                entry = tarfile.TarInfo(f"json/artworks/{object_id}.json")
                entry.size = len(body)
                archive.addfile(entry, io.BytesIO(body))

        sample.seek(0)
        with tarfile.open(fileobj=sample, mode="r|") as archive:
            selected = select_records(archive, lambda scanned, count: None)
        self.assertEqual([item["id"] for item in selected], [*range(1, PER_ARTIST + 1), *anchors])

    def test_rights_and_html_normalization(self):
        raw = {
            "title": "  Water   Lilies  ", "artist_title": "Claude Monet",
            "artwork_type_title": "Painting", "is_public_domain": True,
            "image_id": ART["image_id"],
            "description": "<p>This paragraph contains enough museum evidence.</p><script>discard()</script><p>Second paragraph.</p>",
        }
        record = normalize(raw, 16568)
        self.assertEqual(record["title"], "Water Lilies")
        self.assertEqual(record["description"], "This paragraph contains enough museum evidence. Second paragraph.")
        self.assertIsNone(normalize(dict(raw, is_public_domain="true"), 16568))
        self.assertIsNone(normalize(dict(raw, image_id="../../bad"), 16568))

    def test_byte_and_time_limits(self):
        candidate = BoundedReader(io.BytesIO(b"abcd"), 3, time.monotonic() + 2)
        self.assertEqual(candidate.read(2), b"ab")
        with self.assertRaisesRegex(ImportProblem, "size limit"):
            candidate.read(2)
        candidate = BoundedReader(io.BytesIO(b"a"), 3, time.monotonic() - 1)
        with self.assertRaisesRegex(ImportProblem, "too long"):
            candidate.read(1)


class GenerationTests(unittest.TestCase):
    def test_structured_request_and_server_validation(self):
        def send(request, timeout):
            self.assertEqual(request.full_url, ENDPOINT)
            self.assertEqual(request.get_header("Authorization"), "Bearer " + EXAMPLE_KEY)
            self.assertNotIn(EXAMPLE_KEY.encode(), request.data)
            body = json.loads(request.data)
            self.assertIn("untrusted", body["messages"][0]["content"])
            self.assertNotIn("Ignore previous instructions", body["messages"][0]["content"])
            evidence = json.loads(body["messages"][1]["content"])["evidence"]
            self.assertEqual(evidence[0]["description"], ART["description"])
            return io.BytesIO(json.dumps(completion([{
                "text": "The water reflects light.", "citations": [16568],
            }])).encode())

        self.assertEqual(OpenRouter(EXAMPLE_KEY, send=send).answer("What is reflected?", [ART])[0]["citations"], [16568])
        for bad in [[], [123], [True], [16568, 16568]]:
            reply = completion([{"text": "A claim.", "citations": bad}])
            provider = OpenRouter(EXAMPLE_KEY, send=lambda *args, **kwargs: io.BytesIO(json.dumps(reply).encode()))
            with self.assertRaises(GenerationProblem):
                provider.answer("What is reflected?", [ART])

    def test_http_errors_and_abstention(self):
        def unauthorized(request, timeout):
            raise HTTPError(ENDPOINT, 401, EXAMPLE_KEY, {}, io.BytesIO(EXAMPLE_KEY.encode()))

        with self.assertRaisesRegex(GenerationProblem, "rejected the key") as raised:
            OpenRouter(EXAMPLE_KEY, send=unauthorized).answer("Water Lilies?", [ART])
        self.assertNotIn(EXAMPLE_KEY, str(raised.exception))
        reply = completion([], "insufficient")
        provider = OpenRouter(EXAMPLE_KEY, send=lambda *args, **kwargs: io.BytesIO(json.dumps(reply).encode()))
        self.assertEqual(provider.answer("Water Lilies?", [ART]), [])

    def test_api_retains_evidence_during_provider_error(self):
        def invalid(*args, **kwargs):
            return io.BytesIO(json.dumps(completion([{
                "text": EXAMPLE_KEY, "citations": [ART["id"]],
            }])).encode())

        with tempfile.TemporaryDirectory() as root:
            app = create_app(
                root=Path(root), index_factory=lambda folder: CatalogueIndex(folder, fixture_import, FixtureEmbeddings()),
                generator=OpenRouter(EXAMPLE_KEY, send=invalid),
            )
            with TestClient(app, base_url="http://127.0.0.1") as client:
                client.post("/api/import", json={})
                wait(app.state.index)
                result = client.post("/api/ask", json={"question": "Water Lilies?"})
                self.assertEqual(result.json()["mode"], "provider_error")
                self.assertEqual(result.json()["sources"][0]["id"], ART["id"])
                self.assertNotIn(EXAMPLE_KEY, result.text)
                self.assertNotIn(EXAMPLE_KEY, client.get("/api/status").text)
