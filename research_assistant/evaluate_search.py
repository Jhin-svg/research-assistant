"""Measure whether search finds the passages that answer each question.

Run: python -m research_assistant.evaluate_search          (tuning questions)
     python -m research_assistant.evaluate_search test     (final check only)

data/questions.json lists quotes that would count as evidence from each paper.
Search "finds" a paper if one of its results contains any of those quotes.
"""
import sys

from .passages import load_passages
from .paths import load_questions
from .search import Index


def found_sources(question, results):
    return {
        source for source, quotes in question["evidence"].items()
        if any(r["source"] == source and quote in r["text"]
               for r in results for quote in quotes)
    }


def evaluate(index, questions):
    """Return (found, expected, lines to print). Gap questions have no evidence."""
    total_found = total_expected = 0
    lines = []
    for question in questions:
        expected = set(question["evidence"])
        if not expected:
            continue
        found = found_sources(question, index.search(question["question"]))
        total_found += len(found)
        total_expected += len(expected)
        missed = ", ".join(sorted(expected - found)) or "none"
        lines.append(f"{question['id']} {len(found)}/{len(expected)}  missed: {missed}")
    return total_found, total_expected, lines


def main():
    split = sys.argv[1] if len(sys.argv) > 1 else "dev"
    questions = [q for q in load_questions() if q["split"] == split]
    if not questions:
        sys.exit("Choose dev or test")
    found, expected, lines = evaluate(Index(load_passages()), questions)
    print("\n".join(lines))
    print(f"\nEvidence found: {found} of {expected} ({found / expected:.0%})")


if __name__ == "__main__":
    main()
