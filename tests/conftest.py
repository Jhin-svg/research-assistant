import pytest

from research_assistant import llm


@pytest.fixture(autouse=True)
def separate_spend_file(tmp_path, monkeypatch):
    """Stand-in calls made by tests must never be added to the real spending record."""
    monkeypatch.setattr(llm, "SPEND", tmp_path / "spend.jsonl")
