import json

import pytest

from research_assistant import check, llm

PASSAGES = [{"id": "metr-2025:001", "source": "metr-2025", "section": "Abstract",
             "text": "AI tooling slowed\ndevelopers down."}]


def claim(quote, passage_id="metr-2025:001"):
    return {"number": 1, "claim": "AI was slower", "passage_id": passage_id, "quote": quote}


@pytest.fixture
def prompts(tmp_path, monkeypatch):
    """Replace the model with one that always says yes, and record what it was shown."""
    seen = []
    monkeypatch.setattr(check, "CHECKS", tmp_path)
    monkeypatch.setattr(llm, "ask_json", lambda client, model, system, prompt, *a, **k:
                        seen.append(prompt) or {"reason": "r", "verdict": check.SUPPORTED})
    return seen


def run(item):
    return check.check_claims([item], PASSAGES, client="fake")[1]["verdict"]


def test_real_quote_is_judged_once_then_saved(prompts):
    assert run(claim("slowed developers down.")) == check.SUPPORTED
    assert run(claim("slowed developers down.")) == check.SUPPORTED
    assert len(prompts) == 1


@pytest.mark.parametrize("item", [
    claim("sped developers up"),
    claim("Slowed developers down."),
    claim(""),
    claim("slowed", passage_id="made-up:001"),
])
def test_bad_quote_fails_without_a_model_call(prompts, item):
    assert run(item) == check.NO_QUOTE
    assert prompts == []


def test_judge_sees_only_claim_title_and_passage(prompts):
    run(claim("slowed"))
    assert set(json.loads(prompts[0])) == {"claim", "paper", "passage"}


def test_failed_call_is_never_supported_and_not_saved(prompts, monkeypatch, tmp_path):
    def fail(*args, **kwargs):
        raise RuntimeError("cut off")
    monkeypatch.setattr(llm, "ask_json", fail)
    assert run(claim("slowed")) == check.UNCHECKED
    assert list(tmp_path.iterdir()) == []
