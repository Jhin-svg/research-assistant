"""Where the project keeps its files."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"  # downloaded papers, never committed
PASSAGES = DATA / "processed" / "passages.jsonl"  # never committed
ANSWERS = DATA / "processed" / "answers"  # never committed


def load_sources():
    return json.loads((DATA / "sources.json").read_text(encoding="utf-8"))


def load_questions():
    return json.loads((DATA / "questions.json").read_text(encoding="utf-8"))
