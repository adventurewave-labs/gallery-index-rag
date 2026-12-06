"""Run browser and real catalogue smoke tests inside a Codespace."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

from playwright.sync_api import expect, sync_playwright

from .fixtures import EXAMPLE_KEY

BASE = "http://127.0.0.1:8765"
OUTPUT = Path("qa-output")
PROMPTS = {
    16568: "How does Claude Monet depict water and reflections in Water Lilies?",
    24645: "What is happening in Hokusai’s Under the Wave off Kanagawa?",
    20684: "How does Gustave Caillebotte depict city life in Paris Street; Rainy Day?",
}


def api(path, data=None):
    request = Request(BASE + "/api/" + path, headers={"Content-Type": "application/json"},
                      data=json.dumps(data).encode() if data is not None else None)
    with urlopen(request, timeout=42) as result:
        return json.load(result)


@contextmanager
def server(log, environment, fixture=False):
    if fixture:
        args = ["-m", "uvicorn", "tests.fixtures:fixture_app", "--factory", "--port", "8765"]
    else:
        args = ["-m", "gallery", "--port", "8765"]
    with log.open("wb") as output:
        process = subprocess.Popen([sys.executable, *args], env=environment,
                                   stdout=output, stderr=subprocess.STDOUT)
        try:
            for _ in range(100):
                try:
                    api("status")
                    break
                except URLError:
                    if process.poll() is not None:
                        raise RuntimeError(f"The preview server exited. See {log}.") from None
                    time.sleep(0.2)
            else:
                raise RuntimeError(f"The preview server did not start. See {log}.")
            yield
        finally:
            process.terminate()
            try:
                process.wait(timeout=12)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def fixture_browser(browser, directory):
    log = OUTPUT / "fixture.log"
    environment = {**os.environ, "HF_HUB_DISABLE_TELEMETRY": "1", "GALLERY_FIXTURE_DATA_DIR": directory}
    with server(log, environment, fixture=True):
        page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(BASE)
        expect(page.get_by_role("heading", name="Ask the collection.")).to_be_visible()
        expect(page.get_by_alt_text("Hokusai woodblock print", exact=False)).to_be_visible()
        expect(page.get_by_alt_text("Hokusai woodblock print", exact=False)).to_have_js_property("complete", True)
        if not api("status")["index"]:
            page.locator("#build").click()
        expect(page.get_by_role("button", name="Search collection")).to_be_enabled(timeout=15000)
        page.get_by_role("button", name="Monet’s water").click()
        expect(page.locator("#result-summary .answer-text")).to_contain_text("<strong>Reflections</strong> appear in the work.")
        page.get_by_role("button", name="Open evidence 1, Water Lilies").press("Enter")
        expect(page.get_by_text("Water and reflections.", exact=False)).to_be_visible()
        assert page.locator("#result-summary strong").count() == 0
        assert page.locator("#source-list [onerror]").count() == 0
        expect(page.get_by_role("link", name="Open museum record")).to_have_attribute("href", "https://www.artic.edu/artworks/16568")
        assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
        assert not errors, errors
        assert EXAMPLE_KEY not in page.content()
        page.screenshot(path=OUTPUT / "fixture-mobile.png", full_page=True, animations="disabled")
        page.close()
    assert EXAMPLE_KEY not in log.read_text()


def live_browser(browser, directory, signed):
    environment = {**os.environ, "GALLERY_DATA_DIR": directory, "HF_HUB_DISABLE_TELEMETRY": "1"}
    log = OUTPUT / "live.log"
    with server(log, environment):
        page = browser.new_page(viewport={"width": 1440, "height": 950}, reduced_motion="reduce")
        page.goto(BASE)
        expect(page.locator("#begin")).to_be_enabled()
        page.screenshot(path=OUTPUT / "opening.png", full_page=True, animations="disabled")
        page.locator("#begin").click()
        seen = set()
        deadline = time.monotonic() + 420
        while time.monotonic() < deadline:
            status = api("status")
            seen.add(status["state"])
            if status["state"] == "failed":
                raise AssertionError(status["error"])
            if status["state"] == "ready":
                break
            time.sleep(0.25)
        else:
            raise AssertionError("Live catalogue did not finish in time.")
        snapshot = status["index"]
        assert snapshot["count"] >= 50 and snapshot["dimensions"] == 384, snapshot
        assert snapshot["bytes"] > 1_000_000 and snapshot["scanned"] > snapshot["count"], snapshot
        assert {"fetch", "vectorize", "ready"} <= seen, seen
        expect(page.get_by_role("button", name="Search collection")).to_be_enabled(timeout=10000)
        for expected, question in PROMPTS.items():
            result = api("ask", {"question": question, "generate": False})
            ids = [record["id"] for record in result["sources"]]
            print(f"Retrieval {expected}: {ids}")
            assert result["mode"] == "retrieval" and expected in ids, result
        off_topic = api("ask", {"question": "What is the mass of Jupiter compared to Neptune?", "generate": False})
        print("Off-topic probe:", off_topic["mode"], [r["score"] for r in off_topic["sources"]])
        assert off_topic["mode"] == "no_matches", off_topic
        page.get_by_role("button", name="Monet’s water").click()
        expect(page.get_by_text("Retrieved evidence")).to_be_visible(timeout=45000)
        if signed:
            expect(page.get_by_text("OpenRouter answer", exact=True)).to_be_visible()
        else:
            expect(page.get_by_text("Vector search", exact=True)).to_be_visible()
        page.screenshot(path=OUTPUT / "search.png", full_page=True, animations="disabled")
        page.set_viewport_size({"width": 390, "height": 844})
        page.locator("#source-list summary").first.click()
        assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
        page.screenshot(path=OUTPUT / "mobile.png", full_page=True, animations="disabled")
        page.close()

    with server(OUTPUT / "restart.log", environment):
        assert api("status")["index"] == snapshot
        repeat = api("ask", {"question": PROMPTS[16568], "generate": False})
        assert 16568 in [record["id"] for record in repeat["sources"]]
    print(json.dumps({"index": snapshot, "observed_states": sorted(seen), "live_openrouter": signed}, indent=2))


if __name__ == "__main__":
    OUTPUT.mkdir(exist_ok=True)
    with sync_playwright() as playwright, TemporaryDirectory(prefix="gallery-live-", dir=OUTPUT) as directory:
        browser = playwright.chromium.launch(headless=True)
        try:
            with TemporaryDirectory(prefix="gallery-fixture-", dir=OUTPUT) as fixture_directory:
                fixture_browser(browser, fixture_directory)
            live_browser(browser, directory, bool(os.getenv("OPENROUTER_API_KEY", "").strip()))
        finally:
            browser.close()
