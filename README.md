# Research assistant

Answers a question from several sources, shows where they agree, disagree or say
nothing, and checks that each citation supports its claim.

**Topic:** Do AI coding assistants make developers more productive?

**Status:** sources and draft test questions. No application code yet.

## Planned pipeline

1. **Search:** find the most relevant passages with keyword search.
2. **Write:** a model turns those passages into claims, each with an exact quote.
3. **Check the quote:** code confirms the quote is in the source.
4. **Check the meaning:** a separate model call sees only the claim and the
   passage, and judges whether the claim is supported.
5. **Show:** unsupported claims are removed or clearly marked.

## Data

- `data/sources.json`: the 10 papers, with links and licences. Paper text is
  downloaded locally and is not stored in this repository.
- `data/questions.json`: 15 test questions. Those with `"split": "test"` are kept
  for final testing and are not used for tuning. Expected answers are drafts until
  `checked_against_paper` is `true`.
