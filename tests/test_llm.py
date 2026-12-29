from types import SimpleNamespace as Obj

import pytest

from research_assistant import llm


class FakeClient:
    """Stands in for the API, so tests cost nothing."""

    def __init__(self, stop_reason="end_turn"):
        self.calls = 0
        self.stop_reason = stop_reason
        self.messages = Obj(create=self.create)

    def create(self, **request):
        self.calls += 1
        return Obj(
            stop_reason=self.stop_reason,
            usage=Obj(input_tokens=1_000_000, output_tokens=1_000_000),
            content=[Obj(type="thinking", thinking=""), Obj(type="text", text='{"ok": true}')],
        )


@pytest.fixture(autouse=True)
def temporary_spend_file(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "SPEND", tmp_path / "spend.jsonl")


def ask(client):
    return llm.ask_json(client, llm.FAST, "system", "prompt", {})


def test_cost_is_recorded_and_budget_stops_calls(monkeypatch):
    client = FakeClient()
    assert ask(client) == {"ok": True}
    assert llm.spent() == pytest.approx(0.60)
    monkeypatch.setattr(llm, "BUDGET", 0.50)
    with pytest.raises(SystemExit):
        ask(client)
    assert client.calls == 1


def test_cut_off_reply_is_an_error_but_still_counted():
    with pytest.raises(RuntimeError):
        ask(FakeClient(stop_reason="max_tokens"))
    assert llm.spent() > 0
