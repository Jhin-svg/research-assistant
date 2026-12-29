"""Keyword search with BM25.

Run: python -m research_assistant.search "Do AI assistants make developers faster?"

A passage scores higher when it contains the question's words, and:
- rare words count for more than common ones (idf)
- repeating a word helps less each time (K1)
- long passages don't win just by being long (B)
"""
import math
import re
import sys
from collections import Counter

from .passages import load_passages

K1 = 1.5
B = 0.75
STOPWORDS = set(
    "a an and are as at be been but by can did do does for from had has have how if in "
    "into is it its more of on or than that the their them then there these they this to "
    "was were what when which who why will with".split()
)


def stem(word):
    """Cut common endings, so "developers" and "developer" count as one word."""
    if word.endswith("ies") and len(word) > 5:
        word = word[:-3] + "y"
    elif word.endswith("s") and not word.endswith("ss") and len(word) > 4:
        word = word[:-1]
    for ending in ("ment", "ing", "ed", "er"):
        if word.endswith(ending) and len(word) - len(ending) >= 4:
            return word[: -len(ending)]
    return word


def tokenize(text):
    """Lowercase word stems and numbers. Keeps figures such as 0.086 and 19% whole."""
    words = re.findall(r"\d+(?:\.\d+)?%?|[a-z]+", text.lower())
    return [stem(word) for word in words if word not in STOPWORDS]


class Index:
    def __init__(self, passages):
        self.passages = passages
        self.counts = [Counter(tokenize(p["section"] + " " + p["text"])) for p in passages]
        self.lengths = [sum(c.values()) for c in self.counts]
        self.average = sum(self.lengths) / len(passages)
        containing = Counter(word for c in self.counts for word in c)
        self.idf = {
            word: math.log(1 + (len(passages) - n + 0.5) / (n + 0.5))
            for word, n in containing.items()
        }

    def score(self, words, i):
        length = 1 - B + B * self.lengths[i] / self.average
        total = 0.0
        for word in words:
            count = self.counts[i][word]
            if count:
                total += self.idf[word] * count * (K1 + 1) / (count + K1 * length)
        return total

    def search(self, question, k=8, max_per_source=3):
        """Best k passages. The per-source limit stops one paper filling the list."""
        words = set(tokenize(question))
        scored = [(self.score(words, i), i) for i in range(len(self.passages))]
        results, used = [], Counter()
        for score, i in sorted(scored, key=lambda pair: (-pair[0], pair[1])):
            source = self.passages[i]["source"]
            if score <= 0 or len(results) == k:
                break
            if used[source] < max_per_source:
                used[source] += 1
                results.append({**self.passages[i], "score": round(score, 2)})
        return results


def main():
    if len(sys.argv) < 2:
        sys.exit('Usage: python -m research_assistant.search "your question"')
    for hit in Index(load_passages()).search(" ".join(sys.argv[1:])):
        print(f"\n[{hit['id']}] score {hit['score']} | {hit['section']}\n{hit['text'][:400]}")


if __name__ == "__main__":
    main()
