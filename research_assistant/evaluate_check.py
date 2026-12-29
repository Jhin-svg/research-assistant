"""Compare the checker's verdicts with the labels.

A hand label always replaces the AI-drafted one for the same claim. The report says how
many of each were used, because agreeing with another AI model is weaker evidence.

Run: python -m research_assistant.evaluate_check          (tuning half, shows mistakes)
     python -m research_assistant.evaluate_check test     (final half, numbers only)

Use the final half once, at the end. Looking at its mistakes and then changing the
checker would make the result look better than it is.
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from math import sqrt

from . import llm
from .check import SUPPORTED, UNCHECKED, judge, paper_names
from .passages import load_passages
from .paths import load_claims, load_labels


def likely_range(count, total):
    """95% Wilson interval: where the true rate plausibly lies, given a small sample."""
    if not total:
        return 0.0, 1.0
    z, rate = 1.96, count / total
    middle = rate + z * z / (2 * total)
    spread = z * sqrt(rate * (1 - rate) / total + z * z / (4 * total * total))
    scale = 1 + z * z / total
    return max(0.0, (middle - spread) / scale), min(1.0, (middle + spread) / scale)


def score(pairs):
    """pairs is a list of (label, checker verdict)."""
    done = [(label, verdict) for label, verdict in pairs if verdict != UNCHECKED]
    bad = [verdict for label, verdict in done if label != SUPPORTED]
    good = [verdict for label, verdict in done if label == SUPPORTED]
    return {
        "missed": (sum(v == SUPPORTED for v in bad), len(bad)),
        "false_alarms": (sum(v != SUPPORTED for v in good), len(good)),
        "same_verdict": (sum(label == verdict for label, verdict in done), len(done)),
        "unchecked": len(pairs) - len(done),
    }


def line(name, count, total):
    if not total:
        return f"{name}: no labelled claims yet"
    low, high = likely_range(count, total)
    return f"{name}: {count} of {total} ({count / total:.0%}, likely between {low:.0%} and {high:.0%})"


def main():
    half = sys.argv[1] if sys.argv[1:] else "tune"
    if half not in ("tune", "test"):
        sys.exit("Choose tune or test.")
    hand, draft = load_labels(), load_labels("labels_draft.json")
    labels = {**draft, **hand}
    claims = [c for c in load_claims() if c["half"] == half]
    labelled = [c for c in claims if c["id"] in labels]
    if not labelled:
        sys.exit("No labels yet. Run: python -m research_assistant.label")
    if half == "test" and len(labelled) < len(claims):
        sys.exit(f"Label the whole final half first ({len(labelled)} of {len(claims)} done).")
    passages = {p["id"]: p for p in load_passages()}
    names = paper_names()
    client = llm.make_client()

    def verdict(claim):
        passage = passages[claim["passage_id"]]
        return judge(claim["claim"], passage["text"], names[passage["source"]], client)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(verdict, labelled))
    if half == "tune":
        for claim, result in zip(labelled, results):
            if result["verdict"] != labels[claim["id"]]:
                print(f"\n{claim['id']} ({claim['passage_id']}) {claim['claim']}"
                      f"\n  label:   {labels[claim['id']]} ({'hand' if claim['id'] in hand else 'AI draft'})"
                      f"\n  checker: {result['verdict']} - {result['reason']}")
    scores = score([(labels[c["id"]], r["verdict"]) for c, r in zip(labelled, results)])
    print(f"\n{half} half, {len(labelled)} of {len(claims)} claims labelled")
    print(f"Labels: {sum(c['id'] in hand for c in labelled)} by hand, "
          f"{sum(c['id'] not in hand for c in labelled)} drafted by an AI model")
    both = [i for i in hand if i in draft]
    if both:
        print(line("Hand labels that match the AI draft", sum(hand[i] == draft[i] for i in both), len(both)))
    print(line("Bad citations missed", *scores["missed"]))
    print(line("False alarms on good citations", *scores["false_alarms"]))
    print(line("Exactly the same verdict", *scores["same_verdict"]))
    if scores["unchecked"]:
        print(f"Could not be checked (left out above): {scores['unchecked']}")
    print(f"Spent on this project so far: ${llm.spent():.4f}")


if __name__ == "__main__":
    main()
