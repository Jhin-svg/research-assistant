"""Download each paper from arXiv into data/raw.

Run: python -m research_assistant.download

HTML is tried first because it keeps headings and paragraphs. PDF is the
fallback, for papers that have no HTML version.
"""
import sys
import time

import requests

from .paths import RAW, load_sources

HEADERS = {"User-Agent": "research-assistant-student-project"}
PAUSE_SECONDS = 3  # be polite to arXiv


def looks_right(kind, content):
    if kind == "pdf":
        return content.startswith(b"%PDF")
    return b"ltx_document" in content  # present in every arXiv HTML paper


def download(source):
    """Return the saved path, or None if neither version could be fetched."""
    paper = source["arxiv_id"] + (source["version"] or "")
    for kind in ("html", "pdf"):
        path = RAW / f"{source['id']}.{kind}"
        if path.exists():
            return path
        time.sleep(PAUSE_SECONDS)
        try:
            response = requests.get(
                f"https://arxiv.org/{kind}/{paper}", headers=HEADERS, timeout=60
            )
        except requests.RequestException as error:
            print(f"  {kind}: {error}")
            continue
        if response.ok and looks_right(kind, response.content):
            path.write_bytes(response.content)
            return path
        print(f"  {kind}: not available (HTTP {response.status_code})")
    return None


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    failed = []
    for source in load_sources():
        path = download(source)
        print(f"{source['id']}: {path.name if path else 'FAILED'}")
        if path is None:
            failed.append(source["id"])
    if failed:
        sys.exit(f"Could not download: {', '.join(failed)}")


if __name__ == "__main__":
    main()
