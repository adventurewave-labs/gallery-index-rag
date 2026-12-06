import argparse

import uvicorn


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the gallery-index-rag preview.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8080, type=int)
    options = parser.parse_args()
    uvicorn.run("gallery.app:create_app", factory=True, host=options.host, port=options.port)
