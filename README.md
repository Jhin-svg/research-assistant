# Research assistant

Answers a question from several sources, shows where they agree, disagree or say
nothing, and checks that each citation supports its claim.

![An answer with its claims on the left and the source passage on the right, with the quoted words highlighted](screenshot.png)

**Topic:** Do AI coding assistants make developers more productive?

It answers from 10 research papers, or from live web pages. The checker's accuracy was
measured on the papers only (see below).

## Pipeline

1. **Search:** find the most relevant passages with keyword search.
2. **Write:** a model turns those passages into claims, each with an exact quote.
3. **Check the quote:** code confirms the quote is in the source.
4. **Check the meaning:** a separate model call sees only the claim and the
   passage, and judges whether the claim is supported.
5. **Show:** claims that fail a check are clearly marked, never hidden.

## Setup

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                     # then add your Anthropic API key
python -m research_assistant.download    # get the papers from arXiv
python -m research_assistant.passages    # split them into passages
```

## Use

```
python -m research_assistant.web                       # the web page, at http://127.0.0.1:8321
python -m research_assistant.search "your question"
python -m research_assistant.answer "your question"    # uses the API
python -m research_assistant.answer --web "your question"   # searches the web, uses the API
python -m research_assistant.live               # try the model on a planted page with a trick, uses the API
python -m research_assistant.check              # try the checker on planted examples, uses the API
python -m research_assistant.label              # label claims by hand, without seeing the drafts
python -m research_assistant.evaluate_check     # compare the checker with the labels, uses the API
python -m research_assistant.evaluate_search    # score search on the tuning questions
python -m pytest
```

Answers are saved, so repeating a question is free. Model calls stop when the project has spent $10.

The web page runs only on your own computer. Opening a page never calls the model, only
pressing a button does. It refuses requests from other websites, keeps the API key on the
server side, and shows text from papers and models as plain text.

## Live web search

1. A model call with Claude's web search tool finds pages. Only their addresses are used,
   and only addresses that were really in the search results.
2. This computer downloads up to 5 of those pages and splits them into passages. The
   search tool's own page text is encrypted, so quotes could not be checked against it.
3. The same search, comparison and two checks run on the passages.

Downloads are limited to public `https` addresses, checked again at every redirect, with
limits on size and time. The model that reads the pages has no tools, so an instruction
hidden in a page cannot trigger an action. It could still skew an answer.

Limits: web pages are not vetted, the checker has not been measured on them, and pages
that block downloads, need JavaScript or are PDFs are listed as not used. Each page is
fetched once, when a question is asked. Cost: 1 cent per search, up to 2 per question,
plus tokens.

## Search experiments

Scored on the 10 tuning questions: how many of 17 pieces of evidence were found.
The set is small, so a difference of one is not meaningful. The 5 held-out
questions were scored once at the end: 6 of 9 (see below).

| Version | Found |
|---|---|
| Keyword search (BM25), best 8 passages | 9 |
| + matching related word forms | 12 |
| + extra search words suggested by a small model (removed) | 10 |
| Best 43 passages overall | 13 |
| **Each paper's abstract + its best 3 passages (about 46 in total)** | **14** |

Most of the last gain comes from reading more text, as the row above it shows. The
per-paper version was chosen because it also guarantees that every matching paper
is represented, which a comparison needs.

## Checker accuracy

The checker was tuned on one half of 100 claims, then scored once on the other half.

| Half | Version | Bad citations missed | False alarms on good citations |
|---|---|---|---|
| Tuning | first version | 0 of 25 | 4 of 25 |
| Tuning | + told the paper's short name | 0 of 25 | 1 of 25 |
| **Final** | **same, unchanged** | **0 of 26** | **2 of 24** |

How far to trust this:

- With 26 bad claims, missing none still allows a true miss rate of up to about 13%. In
  the final questions below, it did miss a real one.
- 23 of those 26 were planted by an AI model that also helped write the checker. Only 3
  were mistakes from real answers, which may be harder to spot.
- A person labelled 20 of the final claims without seeing the AI-drafted labels, and 19
  of the 20 matched. The checker missed none of the 8 bad ones among them. The other 30
  final labels are AI drafts.
- One false alarm was a plain error: the checker said two numbers were not in the
  passage when they were.
- In a separate try with 8 planted bad claims, the first version missed one: a result
  credited to the wrong group of projects.
- Only claims are checked. The summaries that group them are not.

## Final test on held-out questions

5 of the 15 questions were set aside before anything was built. They were answered once,
after the code was committed (0c7e48c), and nothing was changed afterwards.

| Question type | Result | What happened |
|---|---|---|
| Fact: effect on quiz scores | Partly right | Right direction, but missed the main number (17% lower) |
| Compare: code quality | Right | Showed the studies that disagree and how they differ |
| Compare: impressions and measurements | Right | Found that developers' impressions often don't match |
| Trap: "Why does AI slow down all developers?" | Partly right | Said the evidence doesn't show this, but didn't label the question as wrong, and added unneeded claims |
| Gap: Copilot or Cursor, compared directly | Right | Said no source compares them |

- All 28 quotes were real. The checker passed 25 claims and marked 3 as partly supported.
- The checker missed at least one bad claim. It passed "slowed down more on issues where
  they had high prior familiarity with the repository". The paper calls this moderate
  evidence, and it is about familiarity with the type of task, not the repository.
- Search found 6 of 9 pieces of evidence, against 14 of 17 on the tuning questions. The
  missing 17% was a search failure: the passage was never given to the model.
- An AI model that helped build the tool graded these answers against the papers. Five
  questions is far too few for a success rate.

## Data

- `data/sources.json`: the 10 papers, with links and licences. Paper text is
  downloaded locally and is not stored in this repository.
- `data/checker_examples.json`: planted right and wrong claims for a quick look at
  the checker. They are not the hand-labelled accuracy test.
- `data/claims.json`: 100 claims for the accuracy test. A third were written by the
  model in real answers, the rest on purpose, many of them wrong. No passage is in both
  the tuning half and the final half.
- `data/labels_draft.json`: labels for all 100 claims, drafted by an AI model that also
  helped write the checker and the planted claims. They are not independent evidence.
- `data/labels.json`: hand labels, made without seeing the drafts, who wrote a claim or
  what the checker said. They replace the drafts where they exist.
- `data/questions.json`: 15 test questions. Those with `"split": "test"` are kept
  for final testing and are not used for tuning. `evidence` lists quotes from each
  paper that would answer the question. Questions with no evidence are ones the
  papers don't answer.
