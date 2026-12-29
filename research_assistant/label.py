"""Label claims by hand. These labels are the answer key for the citation checker.

Run: python -m research_assistant.label

It never shows who wrote a claim or what the checker said, so neither can sway you.
Labels are saved after every answer. Stop with q and carry on later.
"""
import textwrap

from .check import NOT, PARTLY, SUPPORTED
from .passages import load_passages
from .paths import load_claims, load_labels, load_sources, save_labels

KEYS = {"s": SUPPORTED, "p": PARTLY, "n": NOT}
RULES = """Judge only from the passage, not from what you know.
  s  supported         the passage states everything in the claim (rewording is fine)
  p  partly supported  the main point is there, but a detail is missing or wrong, or the
                       claim is stronger, broader or more certain than the passage
  n  not supported     the main point is missing, or the passage says the opposite
  b  go back one       q  save and quit"""


def wrap(text):
    return "\n".join(textwrap.fill(line, 90) for line in text.splitlines())


def main():
    passages = {p["id"]: p for p in load_passages()}
    titles = {s["id"]: s["title"] for s in load_sources()}
    labels = load_labels()
    # Final half first: that is where hand labels matter most.
    claims = sorted(load_claims(), key=lambda claim: claim["half"] != "test")
    print(RULES)
    position = next((i for i, c in enumerate(claims) if c["id"] not in labels), len(claims))
    while position < len(claims):
        claim = claims[position]
        passage = passages[claim["passage_id"]]
        print(f"\n{'=' * 90}\n{position + 1} of {len(claims)}   {titles[passage['source']]}\n")
        print(wrap(passage["text"]))
        print(f"\nCLAIM: {wrap(claim['claim'])}\n")
        try:
            key = input("s / p / n / b / q: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            key = "q"
        if key == "q":
            break
        if key == "b":
            position = max(0, position - 1)
        elif key in KEYS:
            labels[claim["id"]] = KEYS[key]
            save_labels(labels)
            position += 1
        else:
            print(RULES)
    print(f"\nLabelled {len(labels)} of {len(claims)}. Saved in data/labels.json.")


if __name__ == "__main__":
    main()
