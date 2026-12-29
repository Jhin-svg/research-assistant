"""Where the project keeps its files."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"  # downloaded papers, never committed
PASSAGES = DATA / "processed" / "passages.jsonl"  # never committed
ANSWERS = DATA / "processed" / "answers"  # never committed
CHECKS = DATA / "processed" / "checks"  # never committed
WEB = DATA / "processed" / "web"  # pages found by live search, never committed


def load_sources():
    return json.loads((DATA / "sources.json").read_text(encoding="utf-8"))


def load_questions():
    return json.loads((DATA / "questions.json").read_text(encoding="utf-8"))


def load_claims():
    return json.loads((DATA / "claims.json").read_text(encoding="utf-8"))


def load_labels(name="labels.json"):
    """labels.json holds the hand labels, labels_draft.json the ones an AI model drafted."""
    path = DATA / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_labels(labels):
    (DATA / "labels.json").write_text(json.dumps(labels, indent=2) + "\n", encoding="utf-8")
