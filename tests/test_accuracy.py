import pytest

from research_assistant import evaluate_check, label, paths
from research_assistant.check import NOT, PARTLY, SUPPORTED, UNCHECKED


def test_score_counts_missed_and_false_alarms():
    result = evaluate_check.score([
        (NOT, SUPPORTED), (PARTLY, SUPPORTED), (NOT, PARTLY), (PARTLY, PARTLY),
        (SUPPORTED, SUPPORTED), (SUPPORTED, NOT), (NOT, UNCHECKED),
    ])
    assert result == {"missed": (2, 4), "false_alarms": (1, 2), "same_verdict": (2, 6), "unchecked": 1}


def test_likely_range_is_honest_about_small_samples():
    low, high = evaluate_check.likely_range(0, 25)
    assert low == pytest.approx(0, abs=1e-9)
    assert high == pytest.approx(0.133, abs=0.005)


def test_no_passage_is_in_both_halves():
    halves = {}
    for claim in paths.load_claims():
        halves.setdefault(claim["passage_id"], set()).add(claim["half"])
    assert all(len(half) == 1 for half in halves.values())


def test_labels_are_saved_and_can_be_corrected(tmp_path, monkeypatch, capsys):
    claims = [{"id": f"c{i}", "passage_id": "metr-2025:001", "claim": "c", "origin": "planted", "half": "test"}
              for i in range(3)]
    monkeypatch.setattr(paths, "DATA", tmp_path)
    monkeypatch.setattr(label, "load_claims", lambda: claims)
    monkeypatch.setattr(label, "load_sources", lambda: [{"id": "metr-2025", "title": "T"}])
    monkeypatch.setattr(label, "load_passages", lambda: [
        {"id": "metr-2025:001", "source": "metr-2025", "text": "text"}])
    keys = iter(["s", "b", "n", "x", "p", "q"])
    monkeypatch.setattr("builtins.input", lambda _: next(keys))
    label.main()
    assert paths.load_labels() == {"c0": NOT, "c1": PARTLY}
    assert "planted" not in capsys.readouterr().out


def test_every_claim_has_a_draft_label():
    draft = paths.load_labels("labels_draft.json")
    assert set(draft) == {claim["id"] for claim in paths.load_claims()}
    assert set(draft.values()) <= {SUPPORTED, PARTLY, NOT}
