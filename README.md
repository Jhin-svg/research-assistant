# Research assistant

Answers a question from several sources, shows where they agree, disagree or say
nothing, and checks that each citation supports its claim.

**Topic:** Do AI coding assistants make developers more productive?

**Status:** keyword search works and is measured. A model turns the passages into
claims with quotes. The quotes are not checked yet.

## Planned pipeline

1. **Search:** find the most relevant passages with keyword search.
2. **Write:** a model turns those passages into claims, each with an exact quote.
3. **Check the quote:** code confirms the quote is in the source.
4. **Check the meaning:** a separate model call sees only the claim and the
   passage, and judges whether the claim is supported.
5. **Show:** unsupported claims are removed or clearly marked.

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
python -m research_assistant.search "your question"
python -m research_assistant.answer "your question"    # uses the API
python -m research_assistant.evaluate_search    # score search on the tuning questions
python -m pytest
```

Answers are saved, so repeating a question is free. Model calls stop when the project has spent $10.

## Search experiments

Scored on the 10 tuning questions: how many of 17 pieces of evidence were found.
The set is small, so a difference of one is not meaningful. The 5 test questions
have not been scored.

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

## Data

- `data/sources.json`: the 10 papers, with links and licences. Paper text is
  downloaded locally and is not stored in this repository.
- `data/questions.json`: 15 test questions. Those with `"split": "test"` are kept
  for final testing and are not used for tuning. `evidence` lists quotes from each
  paper that would answer the question. Questions with no evidence are ones the
  papers don't answer.
