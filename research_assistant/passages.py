"""Split the papers into passages, each with its own ID.

Run: python -m research_assistant.passages
"""
import json
import re
import sys

from .extract import extract
from .paths import PASSAGES, RAW, load_sources

MAX_WORDS = 200


def split_long(text, max_words=MAX_WORDS):
    """Cut a long paragraph at sentence ends."""
    pieces, current = [], []
    for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text):
        words = sentence.split()
        if current and len(current) + len(words) > max_words:
            pieces.append(" ".join(current))
            current = []
        current += words
        while len(current) > max_words:  # one very long sentence
            pieces.append(" ".join(current[:max_words]))
            current = current[max_words:]
    if current:
        pieces.append(" ".join(current))
    return pieces


def make_passages(source_id, parts, max_words=MAX_WORDS):
    """Join neighbouring paragraphs up to max_words, never across sections."""
    groups = []
    for section, paragraph in parts:
        for piece in split_long(paragraph, max_words):
            size = len(piece.split())
            if groups and groups[-1][0] == section and groups[-1][2] + size <= max_words:
                groups[-1][1].append(piece)
                groups[-1][2] += size
            else:
                groups.append([section, [piece], size])
    return [
        {"id": f"{source_id}:{n:03}", "source": source_id, "section": section,
         "text": "\n".join(pieces)}
        for n, (section, pieces, _) in enumerate(groups, 1)
    ]


def load_passages():
    if not PASSAGES.exists():
        sys.exit("No passages yet. Run: python -m research_assistant.passages")
    with PASSAGES.open(encoding="utf-8") as lines:
        return [json.loads(line) for line in lines]


def main():
    passages = []
    for source in load_sources():
        path = next(
            (p for kind in ("html", "pdf")
             if (p := RAW / f"{source['id']}.{kind}").exists()), None)
        if path is None:
            sys.exit(f"{source['id']} is missing. Run: python -m research_assistant.download")
        found = make_passages(source["id"], extract(path))
        words = sum(len(p["text"].split()) for p in found)
        print(f"{source['id']}: {len(found)} passages, {words} words, from {path.suffix[1:]}")
        passages += found
    PASSAGES.parent.mkdir(parents=True, exist_ok=True)
    with PASSAGES.open("w", encoding="utf-8") as out:
        for passage in passages:
            out.write(json.dumps(passage, ensure_ascii=False) + "\n")
    print(f"Total: {len(passages)} passages")


if __name__ == "__main__":
    main()
