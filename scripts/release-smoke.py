"""Install and test the staged source archive in Rig's disposable Codespace."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("tag")
    args = parser.parse_args()
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", args.tag):
        parser.error("expected a version tag such as v0.1.0")

    version = args.tag.removeprefix("v")
    env = {name: value for name, value in os.environ.items() if name != "OPENROUTER_API_KEY"}
    with tempfile.TemporaryDirectory(prefix="gallery-index-rag-smoke-") as tmp:
        with tarfile.open(args.archive, "r:gz") as archive:
            archive.extractall(tmp, filter="data")
        source = Path(tmp) / f"gallery-index-rag-{version}"
        changelog = (source / "CHANGELOG.md").read_text(encoding="utf-8")
        if f"## {version}" not in changelog.splitlines():
            raise ValueError("source archive version differs from the staged tag")
        subprocess.run([sys.executable, "-m", "venv", ".venv"], cwd=source, env=env, check=True)
        python = source / ".venv/bin/python"
        subprocess.run(
            [python, "-m", "pip", "install", "--quiet", "-r", "requirements.txt", "httpx==0.28.1"],
            cwd=source,
            env=env,
            check=True,
        )
        subprocess.run([python, "-m", "gallery", "--help"], cwd=source, env=env, check=True)
        subprocess.run([python, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=source, env=env, check=True)
    print(f"Installed and tested gallery-index-rag {args.tag} from the source release.")


if __name__ == "__main__":
    main()
